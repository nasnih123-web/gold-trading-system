"""News / economic-calendar ingest: polls the enabled sources, normalizes, de-duplicates, records revisions, raises
high-impact alerts. One failing source never stops the others (each has its own health / back-off, persisted).

Setting `news_sources` (non-secret): {"bls": {"enabled": true}, "irna_economy": {"enabled": true},
"fresh_window_hours": 6, "alert_minutes": 60}. Keys (only `calendar_api_key` for FMP) live in the OS keychain.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import secrets
from app.models import EconomicEvent, MarketProviderState, NewsItemRow, User
from app.modules.market_data.providers import (
    AUTH_ERROR_RETRY_SECONDS,
    ProviderAuthError,
    ProviderHealth,
    RateLimited,
    backoff_seconds,
)
from app.modules.news.core import NEAR_DUP_WINDOW, CalendarEvent, NewsItem
from app.modules.news.prompt_safety import injection_signals
from app.modules.news.sources import SECRET_FOR, SOURCES, Source
from app.services import market_feed
from app.services.notify import notify
from app.services.settings_store import get_setting, set_setting

log = logging.getLogger("gts.news_feed")
SETTING = "news_sources"
_http_override: Any = None


def set_test_http(http: Any) -> None:
    global _http_override
    _http_override = http


def config(db: Session, user: User) -> dict[str, Any]:
    return get_setting(db, user, SETTING, {}) or {}


def save_config(db: Session, user: User, cfg: dict[str, Any]) -> None:
    set_setting(db, user, SETTING, cfg)


def fresh_window(db: Session, user: User) -> timedelta:
    return timedelta(hours=float(config(db, user).get("fresh_window_hours") or 6))


def build_sources(db: Session, user: User) -> list[tuple[Source, bool]]:
    cfg = config(db, user)
    out = []
    for sid, cls in SOURCES.items():
        key = secrets.get_secret(SECRET_FOR[sid], str(user.id)) if sid in SECRET_FOR else None
        src = cls(key, http=_http_override, options=cfg.get(sid) or {})
        # a key-gated source becomes enabled once its key is saved, unless the owner switched it off
        enabled = bool((cfg.get(sid) or {}).get("enabled", cls.default_enabled or (cls.requires_key and bool(key))))
        out.append((src, enabled))
    return out


def _health(db: Session, user: User, sid: str) -> tuple[MarketProviderState | None, ProviderHealth]:
    row = db.get(MarketProviderState, (user.id, f"news:{sid}"))
    return row, (ProviderHealth.from_json(row.health) if row else ProviderHealth(f"news:{sid}"))


def _save(db: Session, user: User, row: MarketProviderState | None, h: ProviderHealth) -> None:
    if row is None:
        db.add(MarketProviderState(user_id=user.id, provider_id=h.provider_id, health=h.as_json()))
    else:
        row.health = h.as_json()


def source_status(db: Session, user: User) -> list[dict[str, Any]]:
    out = []
    for src, enabled in build_sources(db, user):
        _row, h = _health(db, user, src.id)
        miss = src.missing_configuration()
        status = "NOT_CONFIGURED" if miss else ("DISABLED" if not enabled else (h.status if h.total_calls or not src.network
                                                                                  else "ENABLED"))
        if not miss and enabled and not src.network:
            status = "BUILT_IN"
        out.append(src.describe() | {"enabled": enabled, "status": status, "health": h.as_json()})
    return out


def _upsert_event(db: Session, user: User, e: CalendarEvent, now: datetime) -> str:
    row = db.scalar(select(EconomicEvent).where(EconomicEvent.user_id == user.id, EconomicEvent.source_id == e.source_id,
                                                EconomicEvent.external_id == e.external_id))
    if row is None:
        db.add(EconomicEvent(user_id=user.id, source_id=e.source_id, external_id=e.external_id, title=e.title,
                             country=e.country, currency=e.currency, categories=e.categories, impact=e.impact or "LOW",
                             impact_source=e.impact_source, scheduled_at=e.scheduled_at, time_precision=e.time_precision,
                             tentative=e.tentative, actual=e.actual, forecast=e.forecast, previous=e.previous, unit=e.unit,
                             actual_published_at=now if e.actual is not None else None, revisions=[],
                             provenance=e.provenance, source_url=e.source_url, attribution=e.attribution, ingested_at=now))
        return "new"
    changes = []
    for f in ("actual", "forecast", "previous"):
        old, new = getattr(row, f), getattr(e, f)
        if new is not None and new != old:
            changes.append({"at": now.isoformat(), "field": f, "old": old, "new": new})
            if f == "previous" and row.actual_published_at is not None and old is not None:
                row.revised_previous = new  # the prior figure was revised after release
            else:
                setattr(row, f, new)
            if f == "actual" and row.actual_published_at is None:
                row.actual_published_at = now
    if e.scheduled_at != row.scheduled_at:
        changes.append({"at": now.isoformat(), "field": "scheduled_at", "old": row.scheduled_at.isoformat(),
                        "new": e.scheduled_at.isoformat()})
        row.scheduled_at = e.scheduled_at
        row.alerted_at = None
    if e.tentative != row.tentative:
        row.tentative = e.tentative
    if changes:
        row.revisions = [*(row.revisions or []), *changes]
        return "updated"
    return "unchanged"


def _insert_news(db: Session, user: User, n: NewsItem, now: datetime) -> str:
    key = n.dedupe_key
    if db.scalar(select(NewsItemRow.id).where(NewsItemRow.user_id == user.id, NewsItemRow.dedupe_key == key)):
        return "duplicate"
    near = None
    if n.published_at is not None:
        near = db.scalar(select(NewsItemRow.id).where(
            NewsItemRow.user_id == user.id, NewsItemRow.title_key == n.title_key, NewsItemRow.duplicate_of.is_(None),
            NewsItemRow.published_at >= n.published_at - NEAR_DUP_WINDOW,
            NewsItemRow.published_at <= n.published_at + NEAR_DUP_WINDOW))
    row = NewsItemRow(user_id=user.id, source_id=n.source_id, source_name=n.source_name, title=n.title, summary=n.summary,
                      url=n.url, language=n.language, published_at=n.published_at, ingested_at=now, dedupe_key=key,
                      title_key=n.title_key, duplicate_of=near, categories=n.categories, trust=n.trust,
                      provenance=n.provenance, attribution=n.attribution,
                      injection_signals=injection_signals(n.title, n.summary) or None)
    sp = db.begin_nested()
    try:
        db.add(row)
        db.flush()
        sp.commit()
    except IntegrityError:
        sp.rollback()
        return "duplicate"
    return "near_duplicate" if near else "new"


def alerts(db: Session, user: User, now: datetime) -> int:
    minutes = int(config(db, user).get("alert_minutes") or 60)
    due = db.scalars(select(EconomicEvent).where(
        EconomicEvent.user_id == user.id, EconomicEvent.impact == "HIGH", EconomicEvent.alerted_at.is_(None),
        EconomicEvent.scheduled_at > now, EconomicEvent.scheduled_at <= now + timedelta(minutes=minutes))).all()
    for ev in due:
        if ev.time_precision == "DATE_ONLY" and ev.scheduled_at - now > timedelta(minutes=minutes):
            continue
        notify(db, user, "NEWS", f"High-impact event soon: {ev.title}",
               f"{ev.scheduled_at.isoformat()} UTC ({ev.time_precision.lower()}) · {ev.currency or ''} · source {ev.source_id}",
               severity="warning")
        ev.alerted_at = now
    return len(due)


def poll(db: Session, user: User, only: list[str] | None = None) -> dict[str, Any]:
    now = market_feed.clock()
    report: dict[str, Any] = {"sources": {}, "events": {"new": 0, "updated": 0, "unchanged": 0},
                              "news": {"new": 0, "duplicate": 0, "near_duplicate": 0}}
    for src, enabled in build_sources(db, user):
        if only and src.id not in only:
            continue
        row, h = _health(db, user, src.id)
        if src.missing_configuration():
            report["sources"][src.id] = "NOT_CONFIGURED"
            continue
        if not enabled:
            report["sources"][src.id] = "DISABLED"
            continue
        if h.next_retry_at and now < h.next_retry_at:
            report["sources"][src.id] = "SKIPPED_BACKOFF"
            continue
        h.last_attempt_at, h.total_calls = now, h.total_calls + 1
        try:
            evs = src.events(now)
            items = src.news(now)
        except Exception as exc:  # noqa: BLE001 - one source failing is contained
            h.consecutive_failures += 1
            h.total_failures += 1
            h.last_error, h.last_error_at = f"{type(exc).__name__}: {exc}"[:500], now
            wait = (exc.retry_after_seconds or 60.0) if isinstance(exc, RateLimited) else (
                AUTH_ERROR_RETRY_SECONDS if isinstance(exc, ProviderAuthError) else backoff_seconds(h.consecutive_failures))
            h.next_retry_at = now + timedelta(seconds=wait)
            h.status = "RATE_LIMITED" if isinstance(exc, RateLimited) else "ERROR" if isinstance(exc, ProviderAuthError) else "DEGRADED"
            _save(db, user, row, h)
            report["sources"][src.id] = h.status
            continue
        for e in evs:
            report["events"][_upsert_event(db, user, e, now)] += 1
        for n in items:
            report["news"][_insert_news(db, user, n, now)] += 1
        h.consecutive_failures, h.next_retry_at, h.last_success_at, h.status = 0, None, now, "CONNECTED"
        _save(db, user, row, h)
        report["sources"][src.id] = "OK"
    db.flush()
    report["alerts"] = alerts(db, user, now)
    db.commit()
    return report


def run_once() -> int:
    from sqlalchemy.orm import sessionmaker

    from app.database.session import get_engine

    maker = sessionmaker(bind=get_engine(), expire_on_commit=False)
    with maker() as db:
        uids = list(db.scalars(select(User.id).where(User.is_active.is_(True))))
    n = 0
    for uid in uids:
        with maker() as db:
            user = db.get(User, uid)
            if user is None:
                continue
            try:
                poll(db, user)
                n += 1
            except Exception:  # noqa: BLE001
                db.rollback()
                log.exception("news poll failed for user %s", uid)
    return n


async def loop(interval: float, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(run_once)
        except Exception:  # noqa: BLE001
            log.exception("news poll pass failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            pass
