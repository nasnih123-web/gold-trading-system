from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import Notification
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _out(n: Notification) -> dict:
    return {"id": str(n.id), "created_at": n.created_at.isoformat(), "category": n.category, "severity": n.severity,
            "title": n.title, "body": n.body, "data": n.data, "read": n.read_at is not None, "telegram": n.delivered_telegram}


@router.get("")
def list_(unread_only: bool = False, category: str | None = None, limit: int = 200, db: Session = Depends(get_session)) -> list[dict]:
    user = get_or_create_owner(db)
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    if category:
        q = q.where(Notification.category == category)
    return [_out(n) for n in db.scalars(q.order_by(Notification.created_at.desc()).limit(min(limit, 1000)))]


@router.post("/{nid}/read")
def read(nid: UUID, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    n = db.get(Notification, nid)
    if n is None or n.user_id != user.id:
        raise HTTPException(404, "not found")
    n.read_at = n.read_at or utcnow()
    db.commit()
    return _out(n)


@router.post("/read-all")
def read_all(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    r = db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=utcnow()))
    db.commit()
    return {"updated": r.rowcount}  # type: ignore[attr-defined]


audit_router = APIRouter(prefix="/audit", tags=["audit"])


@audit_router.get("")
def audit(limit: int = 200, category: str | None = None, db: Session = Depends(get_session)) -> list[dict]:
    """Recent audit records of this user (config, security, trading, system). Values are what was recorded, never secrets."""
    from app.models import AuditLog

    user = get_or_create_owner(db)
    q = select(AuditLog).where(AuditLog.user_id == user.id)
    if category:
        q = q.where(AuditLog.category == category)
    return [{"at": a.occurred_at.isoformat(), "category": a.category, "action": a.action, "entity_type": a.entity_type,
             "entity_id": a.entity_id} for a in db.scalars(q.order_by(AuditLog.occurred_at.desc()).limit(min(limit, 1000)))]
