import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

ACTIVE_JOB_STATUSES = ("pending", "processing")


def _stamp(**kw) -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), **kw)


class VideoSource(Base):
    __tablename__ = "video_sources"
    __table_args__ = (
        CheckConstraint("source_type IN ('rtsp', 'upload')", name="ck_source_type"),
        CheckConstraint(
            "connection_status IN ('unknown', 'checking', 'online', 'unreachable')",
            name="ck_source_connection_status",
        ),
        CheckConstraint(
            "(source_type = 'rtsp') = (stream_url_encrypted IS NOT NULL)",
            name="ck_source_url_matches_type",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(String(1000), default="")
    source_type: Mapped[str] = mapped_column(String(16))
    stream_url_encrypted: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(200), default="")
    is_enabled: Mapped[bool] = mapped_column(default=True)
    connection_status: Mapped[str] = mapped_column(String(16), default="unknown")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = _stamp()
    updated_at: Mapped[datetime] = _stamp(onupdate=func.now())
    creator = relationship("User", lazy="joined")


class UploadedVideo(Base):
    __tablename__ = "uploaded_videos"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="ck_video_size"),
        CheckConstraint(
            "status IN ('pending_validation', 'ready', 'rejected')", name="ck_video_status"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("video_sources.id", ondelete="SET NULL"), index=True
    )
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24), default="pending_validation")
    rejection_reason: Mapped[str | None] = mapped_column(String(300))
    duration_seconds: Mapped[float | None]
    fps: Mapped[float | None]
    width: Mapped[int | None]
    height: Mapped[int | None]
    codec: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = _stamp(index=True)
    updated_at: Mapped[datetime] = _stamp(onupdate=func.now())
    source = relationship("VideoSource", lazy="joined")
    uploader = relationship("User", lazy="joined")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        CheckConstraint("job_type IN ('metadata', 'integrity_check')", name="ck_job_type"),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')", name="ck_job_status"
        ),
        Index(
            "uq_analysis_jobs_active",
            "video_id",
            "job_type",
            unique=True,
            postgresql_where=text("status IN ('pending', 'processing')"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("uploaded_videos.id", ondelete="CASCADE"), index=True
    )
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    job_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(String(300))
    result: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = _stamp(index=True)
    updated_at: Mapped[datetime] = _stamp(onupdate=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    video = relationship("UploadedVideo", lazy="joined")
