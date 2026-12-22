"""In-app notifications, optionally pushed to Telegram when configured and enabled for that category."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.core import secrets
from app.models import Notification, User
from app.modules.notifications.telegram import TelegramError, send_message
from app.services.settings_store import get_setting

log = logging.getLogger("gts.notify")


def notify(db: Session, user: User, category: str, title: str, body: str | None = None, severity: str = "info",
           data: dict | None = None) -> Notification:
    n = Notification(user_id=user.id, category=category, severity=severity, title=title[:200], body=body, data=data)
    db.add(n)
    db.flush()
    tg = get_setting(db, user, "telegram", {}) or {}
    if tg.get("enabled") and category in set(tg.get("categories") or ["SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM"]):
        token = secrets.get_secret("telegram_bot_token", str(user.id))
        if token and tg.get("chat_id"):
            try:
                send_message(token, str(tg["chat_id"]), f"[GTS] {title}\n{body or ''}")
                n.delivered_telegram = True
            except TelegramError as exc:
                log.warning("telegram delivery failed: %s", exc)
    return n
