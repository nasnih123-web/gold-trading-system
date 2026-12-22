"""Run the SMC detectors together on one candle series (closed bars only unless provisional mode is asked for)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.modules.backtesting.engine import Candle
from app.modules.smc import ALGORITHM_VERSION, DISCLAIMER
from app.modules.smc.common import closed_only
from app.modules.smc.fvg import detect_fvg
from app.modules.smc.liquidity import detect_equal_levels, detect_sweeps
from app.modules.smc.order_blocks import detect_order_blocks
from app.modules.smc.structure import detect_structure, trend_as_of
from app.modules.smc.zones import premium_discount, session_levels

DETECTORS = ("structure", "fvg", "order_blocks", "equal_levels", "sweeps", "premium_discount", "sessions")


def analyze(candles: Sequence[Candle], timeframe: str, *, detectors: Sequence[str] = DETECTORS, swing_length: int = 2,
            fvg_min_size: float = 0.0, equal_tolerance: float = 0.0003, as_of: datetime | None = None,
            provisional: bool = False, source_timezone: str = "UTC") -> dict[str, Any]:
    unknown = set(detectors) - set(DETECTORS)
    if unknown:
        raise ValueError(f"unknown detectors: {sorted(unknown)}")
    p = closed_only(candles, timeframe, as_of)
    cs = p.candles
    m = len(cs) if provisional else p.closed_count
    out: dict[str, Any] = {"algorithm_version": ALGORITHM_VERSION, "disclaimer": DISCLAIMER, "heuristic": True,
                           "timeframe": timeframe, "bars_used": m, "bars_closed": p.closed_count,
                           "provisional_mode": provisional, "as_of": as_of.isoformat() if as_of else None,
                           "parameters": {"swing_length": swing_length, "fvg_min_size": fvg_min_size,
                                          "equal_tolerance": equal_tolerance}}

    def mark(events: list[dict]) -> list[dict]:
        for e in events:
            e.setdefault("provisional", e["confirmed_index"] >= p.closed_count)
        return events

    if "structure" in detectors:
        st = mark(detect_structure(cs, swing_length, m))
        out["structure"] = st
        out["trend"] = trend_as_of(st)
    if "fvg" in detectors:
        out["fvg"] = mark(detect_fvg(cs, fvg_min_size, m))
    if "order_blocks" in detectors:
        out["order_blocks"] = mark(detect_order_blocks(cs, swing_length, m))
    if "equal_levels" in detectors:
        out["equal_levels"] = mark(detect_equal_levels(cs, swing_length, equal_tolerance, m))
    if "sweeps" in detectors:
        out["sweeps"] = mark(detect_sweeps(cs, swing_length, m))
    if "premium_discount" in detectors:
        pd = premium_discount(cs, swing_length, m)
        mark(pd["ranges"])
        out["premium_discount"] = pd
    if "sessions" in detectors:
        out["sessions"] = session_levels(cs, timeframe, p.closed_count, provisional, source_timezone)
    return out
