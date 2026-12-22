"""Current quotes for paper trading and the Markets page.

Priority per symbol: a FRESH provider quote, the owner-entered MANUAL quote, a STALE provider quote, then the synthetic
DEMO quote. Every quote carries data_quality / provenance so DEMO prices can never be mistaken for real ones.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.models import User
from app.services import demo_data
from app.services.settings_store import get_setting


def manual_quotes(db: Session, user: User) -> dict[str, dict[str, Any]]:
    return get_setting(db, user, "manual_quotes", {}) or {}


def all_quotes(db: Session, user: User) -> list[dict[str, Any]]:
    """One quote per instrument. Precedence (documented in docs/reports/INCREMENT_02_MARKET_DATA.md):
    1. the latest provider tick if it is FRESH (age <= max_age_seconds),
    2. otherwise the owner's MANUAL quote,
    3. otherwise a STALE provider tick (shown as STALE; the risk engine refuses it for fills),
    4. otherwise the synthetic DEMO quote.
    Every quote carries provenance, staleness and a quality score so DEMO can never pass for market data."""
    from app.modules.market_data.provenance import quality_score
    from app.modules.market_data.providers import staleness
    from app.services import market_feed

    manual = manual_quotes(db, user)
    now = market_feed.clock()
    limit = market_feed.max_age(db, user)
    failing = {pid for pid, h in market_feed._load_health(db, user).items()
               if h.status in ("DEGRADED", "BACKOFF", "RATE_LIMITED", "ERROR")}
    out = []
    for q in demo_data.quotes(now):
        sym = q["symbol"]
        tick = market_feed.latest_tick(db, user, sym)
        tq = market_feed.tick_quote(tick, now, limit, tick.provider_id in failing) if tick else None
        m = manual.get(sym)
        if tq and tq["staleness"]["state"] == "FRESH":
            out.append(q | tq)
            continue
        if m:
            bid, ask = Decimal(m["bid"]), Decimal(m["ask"])
            st = staleness(datetime.fromisoformat(m["as_of"]), now, limit)
            qs = quality_score("MANUAL", st["age_seconds"], limit, delivery="SNAPSHOT")
            out.append(q | {
                "provider_id": "manual",
                "bid": str(bid), "ask": str(ask), "last_price": str((bid + ask) / 2),
                "change_pct": None,
                "event_timestamp": m["as_of"], "received_timestamp": m["as_of"], "source_timestamp": m["as_of"],
                "data_quality": "MANUAL", "provenance": "MANUAL", "delivery": "SNAPSHOT", "is_demo": False,
                "source": m.get("source"), "staleness": st, "quality": qs.as_json(),
                "fallback_reason": f"provider quote {tq['staleness']['state']}" if tq else None,
            })
            continue
        if tq:
            out.append(q | tq | {"fallback_reason": "only a stale provider quote is available"})
            continue
        qs = quality_score("DEMO", 0, limit, delivery="SNAPSHOT")
        out.append(q | {"provenance": "DEMO", "delivery": "SNAPSHOT", "source_timestamp": q["event_timestamp"],
                        "staleness": staleness(datetime.fromisoformat(q["event_timestamp"]), now, limit),
                        "quality": qs.as_json(), "source": "synthetic (no provider configured)"})
    return out


def quote(db: Session, user: User, symbol: str) -> dict[str, Any] | None:
    return next((q for q in all_quotes(db, user) if q["symbol"] == symbol), None)


def set_manual_quote(db: Session, user: User, symbol: str, bid: Decimal, ask: Decimal, source: str) -> dict[str, Any]:
    from app.services.settings_store import set_setting

    cur = manual_quotes(db, user)
    from app.services import market_feed

    cur[symbol] = {"bid": str(bid), "ask": str(ask), "source": source, "as_of": market_feed.clock().isoformat()}
    set_setting(db, user, "manual_quotes", cur)
    return cur[symbol]
