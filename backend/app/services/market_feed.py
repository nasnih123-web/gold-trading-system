"""Market-data feed service: builds the provider registry for a user, polls it, stores ticks and persists health.

Configuration (setting key `market_providers`, non-secret):
    {"oanda": {"enabled": true, "account_id": "...", "environment": "practice"},
     "twelvedata": {"enabled": true}, "navasan": {"enabled": true, "price_unit": "TOMAN"},
     "priority": {"XAUUSD": ["oanda", "twelvedata"]}, "max_age_seconds": 300}
Keys live in the OS keychain (`oanda_api_token`, `twelvedata_api_key`, `navasan_api_key`), never in this setting.
With no key an adapter is NOT_CONFIGURED and is never called; with the default configuration GTS makes no
market-data network request at all.

The background loop (`loop`) polls every GTS_MARKET_POLL_INTERVAL_SECONDS (default 60 s, off in tests). One failing
provider only marks its own health; the loop and the app keep running.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import secrets
from app.models import MarketProviderState, ProviderTick, User
from app.modules.market_data.adapters import ADAPTERS, SECRET_FOR
from app.modules.market_data.provenance import quality_score
from app.modules.market_data.providers import Clock, ProviderHealth, ProviderRegistry, utcnow
from app.services import demo_data
from app.services.settings_store import get_setting, set_setting

log = logging.getLogger("gts.market_feed")
DEFAULT_MAX_AGE_SECONDS = 300
SETTING = "market_providers"
_http_override: Any = None
_clock_override: Clock | None = None


def set_test_overrides(http: Any = None, clock: Clock | None = None) -> None:
    """Tests inject an httpx.Client with a MockTransport (FIXTURE responses) and a fake clock."""
    global _http_override, _clock_override
    _http_override, _clock_override = http, clock


def clock() -> datetime:
    return (_clock_override or utcnow)()


def config(db: Session, user: User) -> dict[str, Any]:
    return get_setting(db, user, SETTING, {}) or {}


def max_age(db: Session, user: User) -> int:
    v = config(db, user).get("max_age_seconds")
    return int(v) if v else DEFAULT_MAX_AGE_SECONDS


def save_config(db: Session, user: User, cfg: dict[str, Any]) -> None:
    set_setting(db, user, SETTING, cfg)


def _load_health(db: Session, user: User) -> dict[str, ProviderHealth]:
    rows = db.scalars(select(MarketProviderState).where(MarketProviderState.user_id == user.id)).all()
    out = {}
    for r in rows:
        try:
            out[r.provider_id] = ProviderHealth.from_json(r.health)
        except Exception:  # noqa: BLE001 - corrupt health row: start fresh rather than fail
            out[r.provider_id] = ProviderHealth(r.provider_id)
    return out


def _save_health(db: Session, user: User, reg: ProviderRegistry) -> None:
    for pid, h in reg.health.items():
        row = db.get(MarketProviderState, (user.id, pid))
        if row is None:
            db.add(MarketProviderState(user_id=user.id, provider_id=pid, health=h.as_json()))
        else:
            row.health = h.as_json()


def build_registry(db: Session, user: User) -> ProviderRegistry:
    cfg = config(db, user)
    health = _load_health(db, user)
    providers = []
    for pid, cls in ADAPTERS.items():
        pc = cfg.get(pid) or {}
        key = secrets.get_secret(SECRET_FOR[pid], str(user.id))
        providers.append(cls(key, options=pc, http=_http_override, clock=clock))
        h = health.setdefault(pid, ProviderHealth(pid))
        h.enabled = bool(pc.get("enabled", True))
    return ProviderRegistry(providers, health, clock=clock, priority=cfg.get("priority") or {})


def symbols() -> list[str]:
    return [i[0] for i in demo_data.INSTRUMENTS]


def poll(db: Session, user: User, only: list[str] | None = None) -> dict[str, Any]:
    reg = build_registry(db, user)
    res = reg.fetch(only or symbols())
    limit = max_age(db, user)
    stored = duplicates = 0
    for q in res.quotes.values():
        age = (q.received_timestamp - q.source_timestamp).total_seconds() if q.source_timestamp else None
        qs = quality_score(q.provenance, age, limit, has_bid_ask=q.bid is not None and q.ask is not None,
                           delivery=q.delivery)
        row = ProviderTick(user_id=user.id, symbol=q.symbol, provider_id=q.provider_id, provider_symbol=q.provider_symbol,
                           bid=q.bid, ask=q.ask, last=q.last if q.last is not None else q.mid, volume=q.volume,
                           source_timestamp=q.source_timestamp, received_timestamp=q.received_timestamp,
                           provenance=q.provenance, delivery=q.delivery, quality=qs.score, unit=q.unit,
                           meta={**q.meta, "quality_reasons": qs.reasons, "currency": q.currency})
        sp = db.begin_nested()
        try:
            db.add(row)
            db.flush()
            sp.commit()
            stored += 1
        except IntegrityError:  # same provider price at the same source time: already stored
            sp.rollback()
            duplicates += 1
    _save_health(db, user, reg)
    db.commit()
    return {"stored": stored, "duplicates": duplicates, "missing": res.missing, "rejected": res.rejected,
            "attempts": [a.__dict__ for a in res.attempts]}


def latest_tick(db: Session, user: User, symbol: str) -> ProviderTick | None:
    return db.scalars(select(ProviderTick).where(ProviderTick.user_id == user.id, ProviderTick.symbol == symbol)
                      .order_by(ProviderTick.received_timestamp.desc(), ProviderTick.id).limit(1)).first()


def tick_quote(t: ProviderTick, now: datetime, limit: int, provider_failing: bool) -> dict[str, Any]:
    from app.modules.market_data.providers import staleness

    st = staleness(t.source_timestamp, now, limit)
    age = st["age_seconds"]
    qs = quality_score(t.provenance, age, limit, has_bid_ask=t.bid is not None and t.ask is not None,
                       spread_ok=not (t.bid is not None and t.ask is not None and t.ask < t.bid),
                       delivery=t.delivery, provider_failing=provider_failing)
    mid = t.last if t.last is not None else ((t.bid + t.ask) / 2 if t.bid is not None and t.ask is not None else None)
    ts = (t.source_timestamp or t.received_timestamp).isoformat()
    return {
        "provider_id": t.provider_id, "provider_symbol": t.provider_symbol,
        "bid": str(t.bid) if t.bid is not None else None, "ask": str(t.ask) if t.ask is not None else None,
        "last_price": str(mid) if mid is not None else None, "change_pct": None,
        # event_timestamp drives the risk engine's age check; with no source time we fall back to the receive time
        # but staleness reports NO_TIMESTAMP and the quality score drops by 50.
        "event_timestamp": ts, "source_timestamp": t.source_timestamp.isoformat() if t.source_timestamp else None,
        "received_timestamp": t.received_timestamp.isoformat(), "data_quality": t.provenance,
        "provenance": t.provenance, "delivery": t.delivery, "is_demo": False, "unit": t.unit,
        "staleness": st, "quality": qs.as_json(), "source": t.provider_id,
    }


def provider_status(db: Session, user: User) -> list[dict[str, Any]]:
    reg = build_registry(db, user)
    out = []
    for item in reg.status():
        pid = item["id"]
        last = db.scalars(select(ProviderTick.received_timestamp).where(ProviderTick.user_id == user.id,
                                                                          ProviderTick.provider_id == pid)
                          .order_by(ProviderTick.received_timestamp.desc()).limit(1)).first()
        cfg = config(db, user).get(pid) or {}
        out.append(item | {"last_update": last.isoformat() if last else None,
                           "options": {k: v for k, v in cfg.items() if k in ("enabled", "account_id", "environment",
                                                                                  "price_unit", "base_url", "symbol_map")},
                           "secret_name": SECRET_FOR[pid]})
    return out


def run_once() -> dict[str, int]:
    from sqlalchemy.orm import sessionmaker

    from app.database.session import get_engine

    maker = sessionmaker(bind=get_engine(), expire_on_commit=False)
    totals = {"users": 0, "stored": 0}
    with maker() as db:
        uids = list(db.scalars(select(User.id).where(User.is_active.is_(True))))
    for uid in uids:
        with maker() as db:
            user = db.get(User, uid)
            if user is None:
                continue
            reg = build_registry(db, user)
            if not any(p.configured() for p in reg.providers.values()):
                continue  # nothing configured: no network call at all
            try:
                r = poll(db, user)
            except Exception:  # noqa: BLE001 - keep the loop alive
                db.rollback()
                log.exception("market poll failed for user %s", uid)
                continue
            totals["users"] += 1
            totals["stored"] += r["stored"]
    return totals


async def loop(interval: float, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(run_once)
        except Exception:  # noqa: BLE001
            log.exception("market poll pass failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            pass


def as_decimal(v: Any) -> Decimal | None:
    return Decimal(str(v)) if v not in (None, "") else None
