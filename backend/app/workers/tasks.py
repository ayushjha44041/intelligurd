import logging
import subprocess
import uuid
from datetime import timedelta

from sqlalchemy import or_, select, update

from app.core.security import utcnow
from app.database.session import get_sessionmaker
from app.models import AnalysisJob, UploadedVideo, VideoSource
from app.services import media, streams
from app.workers.celery_app import celery

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
# Longer than the task time limit: a job still "processing" after this has lost its worker.
STALE_AFTER = timedelta(minutes=40)


class Retry(Exception):
    """A temporary failure; the job is back in "pending"."""


def _finish(db, job_id: uuid.UUID, status: str, **values) -> None:
    db.execute(
        update(AnalysisJob)
        .where(AnalysisJob.id == job_id)
        .values(status=status, finished_at=None if status == "pending" else utcnow(), **values)
    )
    db.commit()


def _claim(db, job_id: uuid.UUID) -> AnalysisJob | None:
    """Move a job to "processing" exactly once, even if the message is delivered twice."""
    claimed = db.execute(
        update(AnalysisJob)
        .where(
            AnalysisJob.id == job_id,
            or_(
                AnalysisJob.status == "pending",
                (AnalysisJob.status == "processing")
                & (AnalysisJob.started_at < utcnow() - STALE_AFTER),
            ),
        )
        .values(
            status="processing",
            started_at=utcnow(),
            attempts=AnalysisJob.attempts + 1,
            error_message=None,
        )
        .returning(AnalysisJob.id)
    ).scalar()
    db.commit()
    return db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id)) if claimed else None


def run_job(job_id: str) -> None:
    with get_sessionmaker()() as db:
        job = _claim(db, uuid.UUID(job_id))
        if job is None:
            return
        job_id_, attempts, job_type = job.id, job.attempts, job.job_type
        video = db.get(UploadedVideo, job.video_id)
        path = media.video_path(video.stored_name)
        video_id = video.id
        db.commit()  # do not hold a transaction open while FFmpeg runs

        try:
            if job_type == "metadata":
                values = media.probe(path)
                db.execute(
                    update(UploadedVideo)
                    .where(UploadedVideo.id == video_id)
                    .values(status="ready", **values)
                )
                result = values
            else:
                result = media.check_integrity(path)
            _finish(db, job_id_, "completed", result=result)
        except media.InvalidMedia as error:
            # Permanent: retrying cannot repair a bad file.
            if job_type == "metadata":
                db.execute(
                    update(UploadedVideo)
                    .where(UploadedVideo.id == video_id)
                    .values(status="rejected", rejection_reason=str(error))
                )
                path.unlink(missing_ok=True)
            _finish(db, job_id_, "failed", error_message=str(error))
        except (OSError, subprocess.TimeoutExpired):
            log.exception("Job %s hit a temporary error", job_id_)
            db.rollback()
            if attempts < MAX_ATTEMPTS:
                _finish(db, job_id_, "pending", error_message="Temporary error, retrying")
                raise Retry
            _finish(db, job_id_, "failed", error_message="Processing failed after several attempts")
        except Exception:
            log.exception("Job %s failed", job_id_)
            db.rollback()
            _finish(db, job_id_, "failed", error_message="Unexpected processing error")


@celery.task(bind=True, name="intelliguard.run_job", max_retries=MAX_ATTEMPTS)
def run_job_task(self, job_id: str) -> None:
    try:
        run_job(job_id)
    except Retry as error:
        raise self.retry(exc=error, countdown=10 * 2**self.request.retries)


def run_connection_check(source_id: str) -> None:
    with get_sessionmaker()() as db:
        source = db.get(VideoSource, uuid.UUID(source_id))
        if source is None or not source.stream_url_encrypted:
            return
        if not source.is_enabled:
            # Disabled after the check was queued: do not leave it "checking" for ever.
            db.execute(
                update(VideoSource)
                .where(VideoSource.id == source.id, VideoSource.connection_status == "checking")
                .values(connection_status="unknown", updated_at=VideoSource.updated_at)
            )
            db.commit()
            return
        encrypted = source.stream_url_encrypted
        db.commit()
        try:
            online = streams.probe_stream(streams.decrypt_url(encrypted))
        except (streams.StreamError, OSError, ValueError):
            online = False
        # Ignore the answer if the URL was changed while we were checking it.
        db.execute(
            update(VideoSource)
            .where(VideoSource.id == uuid.UUID(source_id), VideoSource.stream_url_encrypted == encrypted)
            .values(
                connection_status="online" if online else "unreachable",
                last_checked_at=utcnow(),
                updated_at=VideoSource.updated_at,  # a check is not an edit
            )
        )
        db.commit()


@celery.task(name="intelliguard.check_connection")
def check_connection_task(source_id: str) -> None:
    run_connection_check(source_id)
