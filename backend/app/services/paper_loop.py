"""Background paper engine (KNOWN finding R7): runs process_market for every user with a PAPER account every N seconds,
so pending orders and paper stop-loss / take-profit work without a page polling /execution/process.

Each pass uses its own session; an error is logged and the next pass runs again. Only PAPER accounts are touched; the
loop never contacts a broker.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.database.session import get_engine
from app.models import TradingAccount, User

log = logging.getLogger("gts.paper_loop")


def run_once() -> dict[str, int]:
    from sqlalchemy.orm import sessionmaker

    from app.services.trading import process_market

    totals = {"users": 0, "filled": 0, "closed": 0, "rejected": 0, "cancelled": 0}
    maker = sessionmaker(bind=get_engine(), expire_on_commit=False)
    with maker() as db:
        uids = list(db.scalars(select(TradingAccount.user_id).where(TradingAccount.account_type == "PAPER",
                                                                    TradingAccount.archived.is_(False)).distinct()))
    for uid in uids:
        with maker() as db:
            user = db.get(User, uid)
            if user is None or not user.is_active:
                continue
            try:
                r = process_market(db, user)
            except Exception:  # noqa: BLE001 - keep the loop alive; the next pass retries
                db.rollback()
                log.exception("paper pass failed for user %s", uid)
                continue
            totals["users"] += 1
            for k in ("filled", "closed", "rejected", "cancelled"):
                totals[k] += r.get(k, 0)
    return totals


async def loop(interval: float, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(run_once)
        except Exception:  # noqa: BLE001 - e.g. database not migrated yet
            log.exception("paper pass failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            pass
