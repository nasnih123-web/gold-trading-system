"""Local Mode has exactly one owner account. Cloud Mode (later) replaces this with real authentication."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User

LOCAL_OWNER_EMAIL = "owner@local.gts"


def get_or_create_owner(db: Session) -> User:
    user = db.scalar(select(User).where(User.email == LOCAL_OWNER_EMAIL))
    if user is None:
        user = User(email=LOCAL_OWNER_EMAIL, display_name="Owner", locale="fa")
        db.add(user)
        db.flush()
    return user
