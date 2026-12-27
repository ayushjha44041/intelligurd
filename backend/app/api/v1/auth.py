import uuid
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_token,
    utcnow,
    verify_password,
)
from app.database.session import get_db
from app.models import Invitation, PasswordResetToken, RefreshSession, User
from app.services import audit
from app.services.mailer import send_password_reset

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE = "ig_refresh"
COOKIE_PATH = "/api/v1/auth"


def _issue(db: Session, response: Response, user: User, family_id: uuid.UUID) -> schemas.TokenOut:
    settings = get_settings()
    token = new_token()
    db.add(
        RefreshSession(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(token),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings.refresh_token_days * 86400,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    return schemas.TokenOut(
        access_token=create_access_token(user.id, family_id), user=schemas.UserOut.of(user)
    )


def _revoke(db: Session, *conditions) -> None:
    db.execute(
        update(RefreshSession)
        .where(RefreshSession.revoked_at.is_(None), *conditions)
        .values(revoked_at=utcnow())
    )


@router.post("/login", response_model=schemas.TokenOut, dependencies=[Depends(rate_limit("login", 10))])
def login(data: schemas.LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    valid = verify_password(data.password, user.password_hash if user else None)
    if not valid or not user.is_active:
        audit.record(db, request, "auth.login_failed", user.id if user else None)
        db.commit()
        raise HTTPException(401, "Invalid email or password")
    audit.record(db, request, "auth.login", user.id)
    return _issue(db, response, user, uuid.uuid4())


@router.post("/refresh", response_model=schemas.TokenOut, dependencies=[Depends(rate_limit("refresh", 60))])
def refresh(
    request: Request,
    response: Response,
    ig_refresh: str | None = Cookie(None),
    db: Session = Depends(get_db),
):
    expired = HTTPException(401, "Session expired")
    if not ig_refresh:
        raise expired
    session = db.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == hash_token(ig_refresh))
        .with_for_update()
    )
    if session is None or session.revoked_at or session.expires_at <= utcnow():
        raise expired
    if session.rotated_at:
        # A rotated token came back: treat it as stolen and end the whole login.
        _revoke(db, RefreshSession.family_id == session.family_id)
        audit.record(db, request, "auth.refresh_reuse_detected", session.user_id)
        db.commit()
        raise expired
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise expired
    session.rotated_at = utcnow()
    return _issue(db, response, user, session.family_id)


@router.post("/logout", response_model=schemas.Message)
def logout(
    request: Request,
    response: Response,
    ig_refresh: str | None = Cookie(None),
    db: Session = Depends(get_db),
):
    if ig_refresh:
        session = db.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == hash_token(ig_refresh))
        )
        if session:
            _revoke(db, RefreshSession.family_id == session.family_id)
            audit.record(db, request, "auth.logout", session.user_id)
            db.commit()
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"message": "Signed out"}


@router.post(
    "/register",
    response_model=schemas.TokenOut,
    status_code=201,
    dependencies=[Depends(rate_limit("register", 10))],
)
def register(data: schemas.RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Invitation only: email and role come from the invitation, never from the client."""
    invite = db.scalar(
        select(Invitation).where(Invitation.token_hash == hash_token(data.token)).with_for_update()
    )
    if invite is None or invite.used_at or invite.expires_at <= utcnow():
        raise HTTPException(400, "Invitation is invalid or has expired")
    user = User(
        email=invite.email,
        full_name=data.full_name,
        password_hash=hash_password(data.password),
        role=invite.role,
    )
    db.add(user)
    invite.used_at = utcnow()
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    db.refresh(user)
    audit.record(db, request, "auth.registered", user.id)
    return _issue(db, response, user, uuid.uuid4())


@router.post(
    "/forgot-password",
    response_model=schemas.Message,
    status_code=202,
    dependencies=[Depends(rate_limit("forgot", 5, 300))],
)
def forgot_password(
    data: schemas.ForgotIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == data.email, User.is_active))
    if user:
        token = new_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=utcnow() + timedelta(minutes=settings.reset_token_minutes),
            )
        )
        audit.record(db, request, "auth.reset_requested", user.id)
        db.commit()
        # The token is in the URL fragment so it never reaches server access logs.
        url = f"{settings.frontend_url}/reset-password#token={token}"
        background.add_task(send_password_reset, user.email, url)
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post(
    "/reset-password",
    response_model=schemas.Message,
    dependencies=[Depends(rate_limit("reset", 10, 300))],
)
def reset_password(data: schemas.ResetIn, request: Request, db: Session = Depends(get_db)):
    reset = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_token(data.token))
        .with_for_update()
    )
    if reset is None or reset.used_at or reset.expires_at <= utcnow():
        raise HTTPException(400, "Reset link is invalid or has expired")
    user = db.get(User, reset.user_id)
    user.password_hash = hash_password(data.password)
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=utcnow())
    )
    _revoke(db, RefreshSession.user_id == user.id)
    audit.record(db, request, "auth.password_reset", user.id)
    db.commit()
    return {"message": "Password updated. You can now sign in."}
