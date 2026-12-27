import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.common import Paging, get_visible, source_out, visible_sources
from app.api.deps import require
from app.core.rate_limit import rate_limit
from app.database.session import get_db
from app.models import User, VideoSource
from app.schemas.video import Page, SourceIn, SourceOut, SourcePatch
from app.services import audit, queue, streams

router = APIRouter(prefix="/sources", tags=["sources"])
manage = require("sources:manage")


def _protect(url: str) -> str:
    try:
        return streams.encrypt_url(streams.validate_url(url))
    except streams.StreamError as error:
        raise HTTPException(422, str(error))


def _set_status(db: Session, source: VideoSource, status: str) -> None:
    """Connection state is not an edit, so updated_at is left alone."""
    db.execute(
        update(VideoSource)
        .where(VideoSource.id == source.id)
        .values(connection_status=status, updated_at=VideoSource.updated_at)
    )


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A source with this name already exists")


@router.get("", response_model=Page[SourceOut])
def list_sources(
    paging: Paging = Depends(),
    search: str = Query("", max_length=100),
    source_type: Literal["rtsp", "upload"] | None = None,
    enabled: bool | None = None,
    user: User = Depends(require("sources:view")),
    db: Session = Depends(get_db),
):
    query = visible_sources(user)
    if search:
        query = query.where(
            VideoSource.name.icontains(search, autoescape=True)
            | VideoSource.location.icontains(search, autoescape=True)
        )
    if source_type:
        query = query.where(VideoSource.source_type == source_type)
    if enabled is not None:
        query = query.where(VideoSource.is_enabled == enabled)
    query = query.order_by(VideoSource.created_at.desc(), VideoSource.id)
    return paging.page(db, query, lambda s: source_out(s, user))


@router.post("", response_model=SourceOut, status_code=201)
def create_source(
    data: SourceIn, request: Request, user: User = Depends(manage), db: Session = Depends(get_db)
):
    source = VideoSource(
        name=data.name,
        description=data.description,
        location=data.location,
        source_type=data.source_type,
        stream_url_encrypted=_protect(data.stream_url.get_secret_value()) if data.stream_url else None,
        is_enabled=data.is_enabled,
        created_by=user.id,
    )
    db.add(source)
    _flush(db)
    audit.record(
        db, request, "sources.created", user.id,
        source_id=str(source.id), name=source.name, type=source.source_type,
        authorization_confirmed=data.authorization_confirmed,
    )
    db.commit()
    db.refresh(source)
    return source_out(source, user)


@router.get("/{source_id}", response_model=SourceOut)
def get_source(
    source_id: uuid.UUID, user: User = Depends(require("sources:view")), db: Session = Depends(get_db)
):
    return source_out(get_visible(db, visible_sources(user), VideoSource, source_id, "Source"), user)


@router.patch("/{source_id}", response_model=SourceOut)
def update_source(
    source_id: uuid.UUID,
    data: SourcePatch,
    request: Request,
    user: User = Depends(manage),
    db: Session = Depends(get_db),
):
    source = get_visible(db, visible_sources(user), VideoSource, source_id, "Source")
    changes = data.model_dump(exclude_unset=True, exclude={"stream_url"})
    for field, value in changes.items():
        setattr(source, field, value)
    changed = sorted(changes)
    if data.stream_url is not None:
        if source.source_type != "rtsp":
            raise HTTPException(422, "Only RTSP sources have a stream URL")
        source.stream_url_encrypted = _protect(data.stream_url.get_secret_value())
        source.connection_status, source.last_checked_at = "unknown", None
        changed.append("stream_url")
    _flush(db)
    # Field names only: values could contain credentials.
    audit.record(
        db, request, "sources.updated", user.id,
        source_id=str(source.id), fields=changed, is_enabled=source.is_enabled,
    )
    db.commit()
    db.refresh(source)
    return source_out(source, user)


@router.delete("/{source_id}", status_code=204)
def delete_source(
    source_id: uuid.UUID, request: Request, user: User = Depends(manage), db: Session = Depends(get_db)
):
    source = get_visible(db, visible_sources(user), VideoSource, source_id, "Source")
    audit.record(db, request, "sources.deleted", user.id, source_id=str(source.id), name=source.name)
    db.delete(source)  # its videos are kept and unlinked
    db.commit()
    return Response(status_code=204)


@router.post(
    "/{source_id}/check",
    response_model=SourceOut,
    status_code=202,
    dependencies=[Depends(rate_limit("check", 20))],
)
def check_source(
    source_id: uuid.UUID, request: Request, user: User = Depends(manage), db: Session = Depends(get_db)
):
    source = get_visible(db, visible_sources(user), VideoSource, source_id, "Source")
    if source.source_type != "rtsp" or not source.is_enabled:
        raise HTTPException(409, "Only enabled RTSP sources can be checked")
    previous = source.connection_status
    _set_status(db, source, "checking")
    audit.record(db, request, "sources.check_requested", user.id, source_id=str(source.id))
    db.commit()
    if not queue.enqueue("connection", str(source.id)):
        _set_status(db, source, previous)
        db.commit()
        raise HTTPException(503, "The background queue is unavailable")
    db.refresh(source)
    return source_out(source, user)
