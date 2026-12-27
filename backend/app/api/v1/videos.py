import hashlib
import shutil
import uuid
from pathlib import Path
from typing import Literal

import anyio
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.api.common import Paging, get_visible, job_out, video_out, visible_sources, visible_videos
from app.api.deps import require
from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.core.security import utcnow
from app.database.session import get_db
from app.models import AnalysisJob, UploadedVideo, User, VideoSource
from app.schemas.video import Page, UploadOut, VideoOut
from app.services import audit, jobs, media
from app.workers.tasks import STALE_AFTER

router = APIRouter(prefix="/videos", tags=["videos"])


def _display_name(filename: str) -> str:
    """Kept for display only; it never becomes part of a path."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    return "".join(c for c in name if c.isprintable()).strip()


async def _receive(request: Request, target: Path, limit: int) -> tuple[int, str]:
    """Stream the body to disk chunk by chunk, enforcing the size limit as it arrives."""
    size, digest = 0, hashlib.sha256()
    async with await anyio.open_file(target, "xb") as handle:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, f"File is larger than {limit // 1024**2} MB")
            digest.update(chunk)
            await handle.write(chunk)
    return size, digest.hexdigest()


@router.post(
    "/upload",
    response_model=UploadOut,
    status_code=201,
    dependencies=[Depends(rate_limit("upload", 30))],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_video(
    request: Request,
    filename: str = Query(min_length=1, max_length=255),
    source_id: uuid.UUID | None = None,
    user: User = Depends(require("video:upload")),
    db: Session = Depends(get_db),
):
    """The request body is the raw file. It is not read until the caller is authorized."""
    settings = get_settings()
    limit = settings.max_upload_mb * 1024**2
    name = _display_name(filename)
    suffix = Path(name).suffix.lower()
    if suffix not in media.EXTENSIONS:
        raise HTTPException(415, "Only MP4, AVI and MOV files are supported")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
    if source_id:
        get_visible(db, visible_sources(user).where(VideoSource.is_enabled), VideoSource, source_id, "Source")
    db.commit()  # release the connection while the file transfers

    video_id = uuid.uuid4()
    stored_name = f"{video_id.hex}{suffix}"
    final = media.video_path(stored_name)
    partial = final.with_name(f"{stored_name}.part")
    saved = False
    try:
        final.parent.mkdir(parents=True, exist_ok=True)
        if declared.isdigit() and shutil.disk_usage(final.parent).free < int(declared) + 512 * 1024**2:
            raise HTTPException(507, "Not enough storage space on the server")
        size, sha256 = await _receive(request, partial, limit)
        if size == 0:
            raise HTTPException(400, "The uploaded file is empty")
        with partial.open("rb") as handle:
            if media.sniff(handle.read(12)) != media.EXTENSIONS[suffix]:
                raise HTTPException(415, "File content does not match its extension")
        partial.rename(final)

        def save():
            video = UploadedVideo(
                id=video_id,
                source_id=source_id,
                uploaded_by=user.id,
                original_filename=name,
                stored_name=stored_name,
                size_bytes=size,
                sha256=sha256,
            )
            db.add(video)
            db.flush()
            job = jobs.create(db, video, "metadata", user.id)
            audit.record(db, request, "videos.uploaded", user.id, video_id=str(video_id), size_bytes=size)
            db.commit()
            return video, job

        video, job = await run_in_threadpool(save)
        saved = True
    except ClientDisconnect:
        raise HTTPException(400, "Upload was interrupted")
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The camera source or account changed during the upload. Try again.")
    except OSError:
        raise HTTPException(507, "The server could not store the file")
    finally:
        partial.unlink(missing_ok=True)
        if not saved:
            final.unlink(missing_ok=True)

    def respond():
        jobs.dispatch(db, job)
        db.refresh(video)
        return {"video": video_out(video), "job": job_out(job)}

    return await run_in_threadpool(respond)


@router.get("", response_model=Page[VideoOut])
def list_videos(
    paging: Paging = Depends(),
    search: str = Query("", max_length=100),
    status: Literal["pending_validation", "ready", "rejected"] | None = None,
    source_id: uuid.UUID | None = None,
    user: User = Depends(require("video:view")),
    db: Session = Depends(get_db),
):
    query = visible_videos(user)
    if search:
        query = query.where(UploadedVideo.original_filename.icontains(search, autoescape=True))
    if status:
        query = query.where(UploadedVideo.status == status)
    if source_id:
        query = query.where(UploadedVideo.source_id == source_id)
    query = query.order_by(UploadedVideo.created_at.desc(), UploadedVideo.id)
    return paging.page(db, query, video_out)


@router.get("/{video_id}", response_model=VideoOut)
def get_video(
    video_id: uuid.UUID, user: User = Depends(require("video:view")), db: Session = Depends(get_db)
):
    return video_out(get_visible(db, visible_videos(user), UploadedVideo, video_id, "Video"))


@router.delete("/{video_id}", status_code=204)
def delete_video(
    video_id: uuid.UUID,
    request: Request,
    user: User = Depends(require("video:delete")),
    db: Session = Depends(get_db),
):
    video = get_visible(db, visible_videos(user), UploadedVideo, video_id, "Video")
    busy = db.scalar(
        select(AnalysisJob.id)
        .where(
            AnalysisJob.video_id == video.id,
            AnalysisJob.status == "processing",
            AnalysisJob.started_at > utcnow() - STALE_AFTER,
        )
        .limit(1)
    )
    if busy:
        raise HTTPException(409, "This video is being processed. Try again when the job finishes.")
    path = media.video_path(video.stored_name)
    audit.record(
        db, request, "videos.deleted", user.id,
        video_id=str(video.id), filename=video.original_filename,
    )
    db.delete(video)
    db.commit()
    path.unlink(missing_ok=True)
    return Response(status_code=204)
