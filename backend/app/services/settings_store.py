"""Per-user, non-secret settings stored in `app_settings` (JSON values)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AppSetting, AuditLog, User


def get_setting(db: Session, user: User, key: str, default: Any = None) -> Any:
    row = db.get(AppSetting, (user.id, key))
    return row.value.get("v", default) if row else default


def set_setting(db: Session, user: User, key: str, value: Any, audit: bool = True) -> None:
    row = db.get(AppSetting, (user.id, key))
    before = row.value.get("v") if row else None
    if row is None:
        db.add(AppSetting(user_id=user.id, key=key, value={"v": value}))
    else:
        row.value = {"v": value}
    if audit:
        db.add(AuditLog(user_id=user.id, category="CONFIG", action="setting.save", entity_type="app_setting", entity_id=key,
                        before={"v": before}, after={"v": value}))
    db.flush()
