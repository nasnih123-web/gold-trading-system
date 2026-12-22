"""Builds the connectors for a user from settings + keychain. Tests can install overrides.

MT5 (Increment 7): the MetaTrader5 package holds ONE terminal link per process, so one MT5ReadConnector is kept per
(user, configuration, password) and reused across requests; when the configuration or password changes the old one
is shut down first, and `shutdown_all()` releases it at application shutdown.
"""

from __future__ import annotations

import hashlib
import json
import threading
from typing import Any

from sqlalchemy.orm import Session

from app.core import secrets
from app.models import User
from app.modules.connectors.broker import BrokerReadConnector, NotConfiguredBroker
from app.modules.connectors.mt5 import MT5ReadConnector
from app.services.settings_store import get_setting

_broker_override: Any = None
_mt5_loader_override: Any = None  # tests: a FIXTURE fake MetaTrader5 module loader
_cache: dict[str, tuple[str, MT5ReadConnector]] = {}
_guard = threading.Lock()


def set_broker_override(connector: Any) -> None:
    global _broker_override
    _broker_override = connector


def set_mt5_loader_override(loader: Any) -> None:
    global _mt5_loader_override
    _mt5_loader_override = loader
    shutdown_all()


def shutdown_all() -> None:
    with _guard:
        for _, conn in _cache.values():
            conn.shutdown()
        _cache.clear()


def broker_for(db: Session, user: User) -> BrokerReadConnector:
    if _broker_override is not None:
        return _broker_override  # type: ignore[no-any-return]
    cfg = get_setting(db, user, "mt5", None)
    uk = str(user.id)
    if not cfg or not cfg.get("enabled"):
        with _guard:
            old = _cache.pop(uk, None)
        if old:
            old[1].shutdown()
        return NotConfiguredBroker()
    pw = secrets.get_secret("mt5_password", uk)
    key = hashlib.sha256(json.dumps([cfg, pw], sort_keys=True, default=str).encode()).hexdigest()
    with _guard:
        hit = _cache.get(uk)
        if hit and hit[0] == key:
            return hit[1]
        if hit:
            hit[1].shutdown()  # configuration changed: release the old terminal link first
        conn = MT5ReadConnector(cfg, pw, loader=_mt5_loader_override)
        _cache[uk] = (key, conn)
        return conn
