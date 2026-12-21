"""Phase 0 trading safety gate.

There is intentionally NO broker adapter implementation and NO order-routing function in the
codebase. This module documents and enforces that invariant so tests can assert it.
"""

from __future__ import annotations

from dataclasses import dataclass

PHASE = 0


@dataclass(frozen=True)
class TradingLockStatus:
    locked: bool
    reasons: tuple[str, ...]


def trading_lock_status(risk_config_confirmed: bool = False) -> TradingLockStatus:
    reasons = [
        "PHASE_0: order execution is not implemented in this build.",
        "NO_BROKER: no broker connector is installed or configured.",
    ]
    if not risk_config_confirmed:
        reasons.append("RISK_NOT_CONFIGURED: risk parameters have not been confirmed by the owner.")
    return TradingLockStatus(locked=True, reasons=tuple(reasons))
