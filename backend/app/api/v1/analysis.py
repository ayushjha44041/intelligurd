"""Background jobs. Phase 2 runs file checks only: there is no AI analysis yet."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.common import Paging, get_visible, job_out, visible_jobs, visible_videos
from app.api.deps import require
from app.core.rate_limit import rate_limit
from app.database.session import get_db
from app.models import AnalysisJob, UploadedVideo, User
from app.schemas.video import JobIn, JobOut, Page
from app.services import audit, jobs

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post(
    "/start",
    response_model=JobOut,
    status_code=202,
    dependencies=[Depends(rate_limit("analysis", 30))],
)
def start(
    data: JobIn,
    request: Request,
    user: User = Depends(require("analysis:start")),
    db: Session = Depends(get_db),
):
    """Ready videos get a full decode check; unvalidated ones retry metadata extraction."""
    video = get_visible(db, visible_videos(user), UploadedVideo, data.video_id, "Video")
    if video.status == "rejected":
        raise HTTPException(409, "This file was rejected and cannot be processed")
    job_type = "integrity_check" if video.status == "ready" else "metadata"
    job = jobs.create(db, video, job_type, user.id)
    audit.record(
        db, request, "analysis.started", user.id,
        job_id=str(job.id), video_id=str(video.id), job_type=job_type,
    )
    db.commit()
    jobs.dispatch(db, job)
    return job_out(job)


@router.get("", response_model=Page[JobOut])
def list_jobs(
    paging: Paging = Depends(),
    status: Literal["pending", "processing", "completed", "failed"] | None = None,
    video_id: uuid.UUID | None = None,
    user: User = Depends(require("analysis:view")),
    db: Session = Depends(get_db),
):
    query = visible_jobs(user)
    if status:
        query = query.where(AnalysisJob.status == status)
    if video_id:
        query = query.where(AnalysisJob.video_id == video_id)
    query = query.order_by(AnalysisJob.created_at.desc(), AnalysisJob.id)
    return paging.page(db, query, job_out)


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: uuid.UUID, user: User = Depends(require("analysis:view")), db: Session = Depends(get_db)
):
    return job_out(get_visible(db, visible_jobs(user), AnalysisJob, job_id, "Job"))
