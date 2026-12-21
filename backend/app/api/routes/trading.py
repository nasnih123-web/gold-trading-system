"""Trading endpoints. Phase 0: every mutating call is refused (fail closed).

These routes exist so the UI can show *why* trading is unavailable. They contain no broker call.
"""
from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.safety import trading_lock_status
from app.schemas.contracts import RiskConfiguration, TradingLock

router = APIRouter(prefix="/trading", tags=["trading (locked)"])


def _locked() -> JSONResponse:
    lock = trading_lock_status()
    return JSONResponse(
        status_code=status.HTTP_423_LOCKED,
        content={"error": "TRADING_LOCKED", "reasons": list(lock.reasons)},
    )


@router.get("/lock", response_model=TradingLock)
def lock() -> TradingLock:
    s = trading_lock_status()
    return TradingLock(locked=s.locked, reasons=list(s.reasons))


@router.post("/orders")
def place_order() -> JSONResponse:
    return _locked()


@router.post("/emergency/{action}")
def emergency(action: str) -> JSONResponse:
    # stop-new-trades | cancel-pending | close-all : demo-only acknowledgment, no side effects.
    return JSONResponse(status_code=status.HTTP_423_LOCKED, content={
        "error": "TRADING_LOCKED", "action": action, "effect": "none",
        "message": "Phase 0 demo: no positions or orders exist to act on."})


@router.get("/risk", response_model=RiskConfiguration)
def risk() -> RiskConfiguration:
    # No values are pre-filled as owner-confirmed.
    return RiskConfiguration()
