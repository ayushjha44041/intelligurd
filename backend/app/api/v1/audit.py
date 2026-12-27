from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common import Paging
from app.api.deps import require
from app.database.session import get_db
from app.models import AuditLog, User
from app.schemas.video import AuditOut, Page

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=Page[AuditOut])
def list_audit_logs(
    paging: Paging = Depends(),
    action: str = Query("", max_length=64),
    _: User = Depends(require("audit:view")),
    db: Session = Depends(get_db),
):
    query = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.user_id)
    if action:
        query = query.where(AuditLog.action.startswith(action, autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(paging.limit)
        .offset(paging.offset)
    )
    items = [
        AuditOut(
            id=log.id, user_email=email, action=log.action, ip_address=log.ip_address,
            details=log.details, created_at=log.created_at,
        )
        for log, email in rows
    ]
    return {"items": items, "total": total, "limit": paging.limit, "offset": paging.offset}
