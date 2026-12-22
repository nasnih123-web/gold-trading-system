"""News and economic calendar API (Increment 3). Every item carries its source, attribution, trust label,
publication time and ingest time. Old items are never labelled new (freshness is computed from publication time)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.database.session import get_session
from app.models import AuditLog, EconomicEvent, NewsItemRow
from app.modules.news.core import CATEGORIES, freshness
from app.modules.news.prompt_safety import NEWS_SYSTEM_RULES, build_news_messages
from app.modules.news.sources import SOURCES
from app.services import market_feed, news_feed
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/news", tags=["news"])
SYMBOL_CURRENCIES = {"XAUUSD": {"USD"}, "XAGUSD": {"USD"}, "DXY": {"USD"}}  # Iranian symbols: IRR + USD (free-market FX)


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def event_out(e: EconomicEvent, as_of: datetime | None = None) -> dict[str, Any]:
    """`as_of` (look-ahead safety): an actual value first seen after `as_of` is hidden, as are revisions after it."""
    hide = as_of is not None and (e.actual_published_at is None or e.actual_published_at > as_of)
    revs = [r for r in (e.revisions or []) if as_of is None or r.get("at", "") <= as_of.isoformat()]
    return {"id": str(e.id), "source_id": e.source_id, "title": e.title, "country": e.country, "currency": e.currency,
            "categories": e.categories, "impact": e.impact, "impact_source": e.impact_source,
            "scheduled_at": e.scheduled_at.isoformat(), "time_precision": e.time_precision, "tentative": e.tentative,
            "actual": None if hide else e.actual, "forecast": e.forecast, "previous": e.previous,
            "revised_previous": None if hide else e.revised_previous, "unit": e.unit,
            "actual_published_at": None if hide else _iso(e.actual_published_at), "revisions": revs,
            "provenance": e.provenance, "source_url": e.source_url, "attribution": e.attribution,
            "ingested_at": e.ingested_at.isoformat()}


def news_out(n: NewsItemRow, now: datetime, window: timedelta) -> dict[str, Any]:
    return {"id": str(n.id), "source_id": n.source_id, "source_name": n.source_name, "title": n.title, "summary": n.summary,
            "url": n.url, "language": n.language, "published_at": _iso(n.published_at), "ingested_at": n.ingested_at.isoformat(),
            "freshness": freshness(n.published_at, now, window), "categories": n.categories, "trust": n.trust,
            "provenance": n.provenance, "attribution": n.attribution,
            "duplicate_of": str(n.duplicate_of) if n.duplicate_of else None, "injection_signals": n.injection_signals}


@router.get("/sources")
def sources(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    cfg = news_feed.config(db, user)
    return {"sources": news_feed.source_status(db, user), "fresh_window_hours": cfg.get("fresh_window_hours") or 6,
            "alert_minutes": cfg.get("alert_minutes") or 60,
            "note": "No news/calendar provider is chosen by default. Official schedules carry dates/times, not forecasts."}


class SourcesCfgIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: dict[str, bool] = Field(default_factory=dict)
    fresh_window_hours: Annotated[float, Field(gt=0, le=72)] | None = None
    alert_minutes: Annotated[int, Field(ge=5, le=1440)] | None = None


@router.put("/sources/config", dependencies=[Depends(require_admin)])
def put_sources(body: SourcesCfgIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    cfg = news_feed.config(db, user)
    before = dict(cfg)
    for sid, on in body.enabled.items():
        if sid not in SOURCES:
            raise HTTPException(404, f"unknown source {sid}")
        cfg[sid] = {**(cfg.get(sid) or {}), "enabled": on}
    if body.fresh_window_hours is not None:
        cfg["fresh_window_hours"] = body.fresh_window_hours
    if body.alert_minutes is not None:
        cfg["alert_minutes"] = body.alert_minutes
    news_feed.save_config(db, user, cfg)
    db.add(AuditLog(user_id=user.id, category="CONFIG", action="news.sources.config", entity_type="setting",
                    entity_id="news_sources", before=before, after=cfg))
    db.commit()
    return sources(db)


@router.post("/refresh")
def refresh(db: Session = Depends(get_session)) -> dict:
    return news_feed.poll(db, get_or_create_owner(db))


@router.get("/calendar")
def calendar(start: datetime | None = None, end: datetime | None = None,
             impact: Annotated[list[Literal["HIGH", "MEDIUM", "LOW"]] | None, Query()] = None,
             currency: Annotated[list[str] | None, Query()] = None, country: Annotated[list[str] | None, Query()] = None,
             category: Annotated[list[str] | None, Query()] = None, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    now = market_feed.clock()
    start = start or now - timedelta(days=1)
    end = end or start + timedelta(days=8)
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(422, "start/end need a time zone (e.g. 2026-12-22T00:00:00Z)")
    if end - start > timedelta(days=62):
        raise HTTPException(422, "range larger than 62 days")
    q = select(EconomicEvent).where(EconomicEvent.user_id == user.id, EconomicEvent.scheduled_at >= start,
                                    EconomicEvent.scheduled_at < end)
    if impact:
        q = q.where(EconomicEvent.impact.in_(impact))
    if currency:
        q = q.where(EconomicEvent.currency.in_([c.upper() for c in currency]))
    if country:
        q = q.where(EconomicEvent.country.in_([c.upper() for c in country]))
    rows = db.scalars(q.order_by(EconomicEvent.scheduled_at, EconomicEvent.title)).all()
    if category:
        rows = [r for r in rows if set(category) & set(r.categories or [])]
    return {"start": start.isoformat(), "end": end.isoformat(), "now": now.isoformat(),
            "events": [event_out(r) for r in rows]}


@router.get("/items")
def items(category: str | None = None, include_duplicates: bool = False, limit: int = 100,
          db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    now = market_feed.clock()
    window = news_feed.fresh_window(db, user)
    if category and category not in CATEGORIES:
        raise HTTPException(422, "unknown category")
    q = select(NewsItemRow).where(NewsItemRow.user_id == user.id)
    if not include_duplicates:
        q = q.where(NewsItemRow.duplicate_of.is_(None))
    rows = db.scalars(q.order_by(NewsItemRow.published_at.desc().nulls_last(), NewsItemRow.ingested_at.desc())
                      .limit(max(1, min(limit, 500)))).all()
    if category:
        rows = [r for r in rows if category in (r.categories or [])]
    return {"now": now.isoformat(), "fresh_window_hours": window.total_seconds() / 3600,
            "items": [news_out(r, now, window) for r in rows]}


@router.get("/markers")
def markers(symbol: str, start: datetime, end: datetime, as_of: datetime | None = None,
            min_impact: Literal["HIGH", "MEDIUM", "LOW"] = "HIGH", db: Session = Depends(get_session)) -> dict:
    """Calendar events to draw on a chart. With `as_of` (backtests / replays) nothing first seen after that time is
    returned: actual values and revisions are hidden; scheduled times are public in advance and stay."""
    user = get_or_create_owner(db)
    if start.tzinfo is None or end.tzinfo is None or (as_of is not None and as_of.tzinfo is None):
        raise HTTPException(422, "times need a time zone")
    levels = {"HIGH": ["HIGH"], "MEDIUM": ["HIGH", "MEDIUM"], "LOW": ["HIGH", "MEDIUM", "LOW"]}[min_impact]
    ccys = SYMBOL_CURRENCIES.get(symbol, {"USD", "IRR"})
    rows = db.scalars(select(EconomicEvent).where(EconomicEvent.user_id == user.id, EconomicEvent.scheduled_at >= start,
                                                  EconomicEvent.scheduled_at <= end, EconomicEvent.impact.in_(levels))
                      .order_by(EconomicEvent.scheduled_at)).all()
    rows = [r for r in rows if (r.currency or "").upper() in ccys]
    return {"symbol": symbol, "as_of": _iso(as_of), "markers": [event_out(r, as_of) for r in rows]}


@router.get("/alerts")
def upcoming_alerts(hours: int = 24, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    now = market_feed.clock()
    rows = db.scalars(select(EconomicEvent).where(EconomicEvent.user_id == user.id, EconomicEvent.impact == "HIGH",
                                                  EconomicEvent.scheduled_at > now - timedelta(hours=1),
                                                  EconomicEvent.scheduled_at <= now + timedelta(hours=max(1, min(hours, 168))))
                      .order_by(EconomicEvent.scheduled_at)).all()
    return {"now": now.isoformat(), "events": [event_out(r) for r in rows]}


class AiBriefIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=2000)
    item_ids: list[str] = Field(default_factory=list, max_length=30)


@router.post("/ai-brief")
def ai_brief(body: AiBriefIn, db: Session = Depends(get_session)) -> dict:
    """AI summary of selected headlines. Headlines go in an untrusted-data envelope; the AI returns text only and has
    no order, sizing or risk capability (gateway has no tools)."""
    from app.api.routes.ai import _order
    from app.modules.ai import gateway as G

    user = get_or_create_owner(db)
    now = market_feed.clock()
    window = news_feed.fresh_window(db, user)
    q = select(NewsItemRow).where(NewsItemRow.user_id == user.id)
    rows = db.scalars(q.order_by(NewsItemRow.published_at.desc().nulls_last()).limit(30)).all()
    if body.item_ids:
        rows = [r for r in rows if str(r.id) in set(body.item_ids)]
    data = [{"source": r.source_name, "published_at": _iso(r.published_at), "title": r.title, "summary": r.summary,
             "url": r.url} for r in rows]
    msgs = build_news_messages(body.question, data)
    try:
        res = G.complete(msgs, _order(db, None, None))
    except G.AIError as exc:
        raise HTTPException(409 if exc.status == "NOT_CONFIGURED" else 502, f"{exc.status}: {exc}") from exc
    return {"content": res.content, "provider": res.provider, "model": res.model,
            "items": [news_out(r, now, window) for r in rows], "rules": NEWS_SYSTEM_RULES,
            "disclaimer": "AI output from untrusted third-party text - not financial advice; it cannot place orders."}
