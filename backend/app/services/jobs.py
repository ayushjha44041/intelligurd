import uuid

from fastapi import HTTPException
from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models import ACTIVE_JOB_STATUSES, AnalysisJob, UploadedVideo
from app.services import queue
from app.workers.tasks import STALE_AFTER


def create(db: Session, video: UploadedVideo, job_type: str, user_id: uuid.UUID) -> AnalysisJob:
    """Add a job to the current transaction, first closing any abandoned one."""
    db.execute(
        update(AnalysisJob)
        .where(
            AnalysisJob.video_id == video.id,
            AnalysisJob.status.in_(ACTIVE_JOB_STATUSES),
            or_(
                (AnalysisJob.status == "processing") & (AnalysisJob.started_at < utcnow() - STALE_AFTER),
                (AnalysisJob.status == "pending") & (AnalysisJob.updated_at < utcnow() - STALE_AFTER),
            ),
        )
        .values(status="failed", finished_at=utcnow(), error_message="Abandoned by the worker")
    )
    job = AnalysisJob(video=video, job_type=job_type, requested_by=user_id)
    db.add(job)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A job for this video is already pending or processing")
    return job


def dispatch(db: Session, job: AnalysisJob) -> None:
    """Call after commit, so the worker can see the row."""
    if not queue.enqueue("job", str(job.id)):
        job.status, job.finished_at = "failed", utcnow()
        job.error_message = "The background queue is unavailable. Start the job again later."
        db.commit()
    db.refresh(job)
