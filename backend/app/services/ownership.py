"""Tenant ownership checks for resources referenced by ID (review finding B1).

Every lookup of a strategy or strategy version that arrives in a request body or path must go through these helpers:
a version is owned through its strategy (`StrategyVersion.strategy_id -> Strategy.user_id`). A foreign or unknown ID
is answered as "not found" so its existence is not revealed to another tenant.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Strategy, StrategyVersion, User


class NotOwned(LookupError):
    """The resource does not exist or belongs to another user (callers answer 404)."""


def owned_strategy(db: Session, user: User, strategy_id: UUID) -> Strategy:
    s = db.get(Strategy, strategy_id)
    if s is None or s.user_id != user.id:
        raise NotOwned("strategy not found")
    return s


def owned_version(db: Session, user: User, version_id: UUID) -> StrategyVersion:
    v = db.get(StrategyVersion, version_id)
    s = db.get(Strategy, v.strategy_id) if v is not None else None
    if v is None or s is None or s.user_id != user.id:
        raise NotOwned("strategy version not found")
    return v
