import uuid

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, utcnow
from app.database.session import get_db
from app.models import RefreshSession, User

bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        user_id, family_id = uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"])
    except (jwt.PyJWTError, ValueError):
        raise unauthorized
    # Logout and password reset take effect immediately, not only at token expiry.
    live = db.scalar(
        select(RefreshSession.id)
        .where(
            RefreshSession.family_id == family_id,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > utcnow(),
        )
        .limit(1)
    )
    user = db.get(User, user_id)
    if live is None or user is None or not user.is_active:
        raise unauthorized
    return user


def require(permission: str):
    def dependency(user: User = Depends(current_user)) -> User:
        if permission not in {p.code for p in user.role.permissions}:
            raise HTTPException(403, "You do not have permission to do this")
        return user

    return dependency
