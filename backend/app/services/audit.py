import uuid

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session, request: Request | None, action: str, user_id: uuid.UUID | None = None, **details
) -> None:
    """Add an audit row to the caller's transaction. Never pass secrets in details."""
    ip = request.client.host if request and request.client else None
    db.add(AuditLog(user_id=user_id, action=action, ip_address=ip, details=details))
