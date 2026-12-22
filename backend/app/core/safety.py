"""Trading safety invariant.

There is intentionally NO live broker order adapter and NO broker order-routing function in the codebase: only
the paper (simulated) execution engine fills orders. This module documents the invariant so tests can assert it.
"""

from __future__ import annotations

from dataclasses import dataclass

PHASE = 4  # roadmap phases 0-4 delivered in part; live execution intentionally excluded


@dataclass(frozen=True)
class TradingLockStatus:
    locked: bool
    reasons: tuple[str, ...]


def trading_lock_status(risk_config_confirmed: bool = False) -> TradingLockStatus:
    reasons = [
        "LIVE_ADAPTER_NOT_INCLUDED: this build contains no live order adapter; only paper trading runs.",
        "NO_BROKER: no broker connector is configured.",
    ]
    if not risk_config_confirmed:
        reasons.append("RISK_NOT_CONFIGURED: risk parameters have not been confirmed by the owner.")
    return TradingLockStatus(locked=True, reasons=tuple(reasons))
