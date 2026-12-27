"""Pagination, record visibility and response mapping."""

import uuid

from fastapi import HTTPException, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.permissions import OPERATOR
from app.models import AnalysisJob, UploadedVideo, User, VideoSource
from app.schemas.video import JobOut, SourceOut, VideoOut
from app.services import streams


class Paging:
    def __init__(self, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        self.limit, self.offset = limit, offset

    def page(self, db: Session, query: Select, mapper) -> dict:
        total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = db.scalars(query.limit(self.limit).offset(self.offset)).all()
        return {
            "items": [mapper(row) for row in rows],
            "total": total,
            "limit": self.limit,
            "offset": self.offset,
        }


def restricted(user: User) -> bool:
    """Operators only work with enabled sources and what was recorded from them."""
    return user.role.name == OPERATOR


def visible_sources(user: User) -> Select:
    query = select(VideoSource)
    return query.where(VideoSource.is_enabled) if restricted(user) else query


def visible_videos(user: User) -> Select:
    query = select(UploadedVideo)
    if restricted(user):
        disabled = select(VideoSource.id).where(~VideoSource.is_enabled)
        query = query.where(
            UploadedVideo.source_id.is_(None) | UploadedVideo.source_id.not_in(disabled)
        )
    return query


def visible_jobs(user: User) -> Select:
    query = select(AnalysisJob)
    if restricted(user):
        ids = visible_videos(user).with_only_columns(UploadedVideo.id)
        query = query.where(AnalysisJob.video_id.in_(ids))
    return query


def get_visible(db: Session, query: Select, model, identifier: uuid.UUID, label: str):
    row = db.scalar(query.where(model.id == identifier))
    if row is None:
        raise HTTPException(404, f"{label} not found")
    return row


def source_out(source: VideoSource, user: User) -> SourceOut:
    masked = None
    manages = "sources:manage" in {p.code for p in user.role.permissions}
    if manages and source.stream_url_encrypted:
        try:
            masked = streams.mask_url(streams.decrypt_url(source.stream_url_encrypted))
        except streams.StreamError:
            masked = "unreadable"
    fields = (
        "id name description location source_type is_enabled connection_status "
        "last_checked_at created_at updated_at"
    ).split()
    return SourceOut(
        **{f: getattr(source, f) for f in fields},
        masked_url=masked,
        created_by=source.creator.full_name if source.creator else None,
    )


def video_out(video: UploadedVideo) -> VideoOut:
    fields = (
        "id source_id original_filename size_bytes sha256 status rejection_reason "
        "duration_seconds fps width height codec created_at updated_at"
    ).split()
    return VideoOut(
        **{f: getattr(video, f) for f in fields},
        source_name=video.source.name if video.source else None,
        uploaded_by=video.uploader.full_name if video.uploader else None,
    )


def job_out(job: AnalysisJob) -> JobOut:
    fields = (
        "id video_id job_type status attempts error_message result "
        "created_at updated_at started_at finished_at"
    ).split()
    return JobOut(**{f: getattr(job, f) for f in fields}, video_name=job.video.original_filename)
