"""Builds the connectors for a user from settings + keychain. Tests can install overrides."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core import secrets
from app.models import User
from app.modules.connectors.broker import BrokerReadConnector, NotConfiguredBroker
from app.modules.connectors.mt5 import MT5ReadConnector
from app.services.settings_store import get_setting

_broker_override: Any = None


def set_broker_override(connector: Any) -> None:
    global _broker_override
    _broker_override = connector


def broker_for(db: Session, user: User) -> BrokerReadConnector:
    if _broker_override is not None:
        return _broker_override  # type: ignore[no-any-return]
    cfg = get_setting(db, user, "mt5", None)
    if not cfg or not cfg.get("enabled"):
        return NotConfiguredBroker()
    return MT5ReadConnector(cfg, secrets.get_secret("mt5_password", str(user.id)))
