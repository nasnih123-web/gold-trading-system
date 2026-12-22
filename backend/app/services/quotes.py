"""Current quotes for paper trading and the Markets page.

Priority per symbol: an owner-entered MANUAL quote (Settings -> Market Data / Markets page), otherwise the synthetic
DEMO quote. Every quote carries data_quality so DEMO prices can never be mistaken for real ones.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.models import User
from app.services import demo_data
from app.services.settings_store import get_setting


def manual_quotes(db: Session, user: User) -> dict[str, dict[str, Any]]:
    return get_setting(db, user, "manual_quotes", {}) or {}


def all_quotes(db: Session, user: User) -> list[dict[str, Any]]:
    manual = manual_quotes(db, user)
    out = []
    for q in demo_data.quotes():
        m = manual.get(q["symbol"])
        if m:
            bid, ask = Decimal(m["bid"]), Decimal(m["ask"])
            out.append(q | {
                "provider_id": "manual",
                "bid": str(bid), "ask": str(ask), "last_price": str((bid + ask) / 2),
                "change_pct": None,
                "event_timestamp": m["as_of"], "received_timestamp": m["as_of"],
                "data_quality": "MANUAL", "is_demo": False, "source": m.get("source"),
            })
        else:
            out.append(q)
    return out


def quote(db: Session, user: User, symbol: str) -> dict[str, Any] | None:
    return next((q for q in all_quotes(db, user) if q["symbol"] == symbol), None)


def set_manual_quote(db: Session, user: User, symbol: str, bid: Decimal, ask: Decimal, source: str) -> dict[str, Any]:
    from app.services.settings_store import set_setting

    cur = manual_quotes(db, user)
    cur[symbol] = {"bid": str(bid), "ask": str(ask), "source": source, "as_of": datetime.now(UTC).isoformat()}
    set_setting(db, user, "manual_quotes", cur)
    return cur[symbol]
