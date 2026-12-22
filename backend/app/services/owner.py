"""Who a request acts for. Token mode: the single local owner. Users mode: the signed-in local user."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User

LOCAL_OWNER_EMAIL = "owner@local.gts"


def get_or_create_owner(db: Session) -> User:
    """The user this request acts for: the signed-in user (users mode) or the local owner (token mode)."""
    from app.core.security import current_user_id

    uid = current_user_id.get()
    if uid is not None:
        u = db.get(User, uid)
        if u is not None:
            return u
    user = db.scalar(select(User).where(User.email == LOCAL_OWNER_EMAIL))
    if user is None:
        # Several first requests can arrive at once on a fresh database; the loser of the insert race re-reads the row
        # instead of failing with a 500 (which also lacks CORS headers and showed up as a CORS error in the UI).
        from sqlalchemy.exc import IntegrityError

        try:
            with db.begin_nested():
                user = User(email=LOCAL_OWNER_EMAIL, display_name="Owner", locale="fa")
                db.add(user)
                db.flush()
        except IntegrityError:
            user = db.scalar(select(User).where(User.email == LOCAL_OWNER_EMAIL))
            if user is None:
                raise
    return user
