from datetime import timedelta

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import current_user, require
from app.core.config import get_settings
from app.core.permissions import ADMIN
from app.core.security import hash_token, new_token, utcnow
from app.database.session import get_db
from app.models import Invitation, PasswordResetToken, RefreshSession, Role, User
from app.schemas.video import UserPatch
from app.services import audit

router = APIRouter(tags=["users"])


@router.get("/users/me", response_model=schemas.UserOut)
def me(user: User = Depends(current_user)):
    return schemas.UserOut.of(user)


@router.get("/users", response_model=list[schemas.UserOut])
def list_users(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _: User = Depends(require("users:view")),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.created_at, User.id).limit(limit).offset(offset))
    return [schemas.UserOut.of(u) for u in users]


@router.post("/invitations", response_model=schemas.InviteOut, status_code=201)
def invite(
    data: schemas.InviteIn,
    request: Request,
    admin: User = Depends(require("users:manage")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if db.scalar(select(User.id).where(User.email == data.email)):
        raise HTTPException(409, "An account with this email already exists")
    # A new invitation replaces any unused one for the same address.
    db.execute(
        update(Invitation)
        .where(Invitation.email == data.email, Invitation.used_at.is_(None))
        .values(expires_at=utcnow())
    )
    token = new_token()
    invitation = Invitation(
        email=data.email,
        role=db.scalar(select(Role).where(Role.name == data.role)),
        token_hash=hash_token(token),
        invited_by=admin.id,
        expires_at=utcnow() + timedelta(hours=settings.invitation_hours),
    )
    db.add(invitation)
    audit.record(db, request, "users.invited", admin.id, email=data.email, role=data.role)
    db.commit()
    return schemas.InviteOut(
        email=data.email,
        role=data.role,
        expires_at=invitation.expires_at,
        invite_url=f"{settings.frontend_url}/register#token={token}",
    )


@router.patch("/users/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: uuid.UUID,
    data: UserPatch,
    request: Request,
    admin: User = Depends(require("users:manage")),
    db: Session = Depends(get_db),
):
    """Disable, enable or change the role of another account."""
    if user_id == admin.id:
        raise HTTPException(409, "You cannot disable or change the role of your own account")
    # Lock all administrators so two of them cannot remove each other at the same moment.
    admins = db.scalars(
        select(User)
        .join(Role)
        .where(Role.name == ADMIN, User.is_active)
        .order_by(User.id)
        .with_for_update(of=User)
        .execution_options(populate_existing=True)
    ).unique()
    if admin.id not in {a.id for a in admins}:
        raise HTTPException(403, "You do not have permission to do this")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")

    changes = []
    if data.role and data.role != user.role.name:
        changes.append(("users.role_changed", {"from": user.role.name, "to": data.role}))
        user.role = db.scalar(select(Role).where(Role.name == data.role))
    if data.is_active is not None and data.is_active != user.is_active:
        changes.append(("users.enabled" if data.is_active else "users.disabled", {}))
        user.is_active = data.is_active

    if changes:
        # End every session so the change applies at once, and void outstanding tokens.
        db.execute(
            update(RefreshSession)
            .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=utcnow())
        )
        db.execute(
            update(Invitation)
            .where(Invitation.invited_by == user.id, Invitation.used_at.is_(None))
            .values(expires_at=utcnow())
        )
    for action, details in changes:
        audit.record(db, request, action, admin.id, target_user_id=str(user.id), **details)
    db.commit()
    return schemas.UserOut.of(user)
