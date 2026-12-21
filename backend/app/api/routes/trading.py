"""Trading endpoints. Phase 0: every mutating call is refused (fail closed).

These routes exist so the UI can show *why* trading is unavailable. They contain no broker call.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.safety import trading_lock_status
from app.database.session import get_session
from app.models import AuditLog
from app.models import RiskConfiguration as RiskRow
from app.schemas.contracts import RiskConfiguration, TradingLock
from app.services.owner import get_or_create_owner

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
    return JSONResponse(
        status_code=status.HTTP_423_LOCKED,
        content={
            "error": "TRADING_LOCKED",
            "action": action,
            "effect": "none",
            "message": "Phase 0 demo: no positions or orders exist to act on.",
        },
    )


RISK_FIELDS = (
    "risk_per_trade",
    "daily_loss_limit",
    "weekly_loss_limit",
    "monthly_loss_limit",
    "maximum_drawdown",
    "aggregate_risk_limit",
    "maximum_positions",
    "maximum_leverage",
)
Pct = Annotated[Decimal, Field(gt=0, le=100)]


class RiskDraftIn(BaseModel):
    """Owner's draft limits. Saving a draft never enables trading and never marks it confirmed."""

    model_config = ConfigDict(extra="forbid")
    risk_per_trade: Pct | None = None
    daily_loss_limit: Pct | None = None
    weekly_loss_limit: Pct | None = None
    monthly_loss_limit: Pct | None = None
    maximum_drawdown: Pct | None = None
    aggregate_risk_limit: Pct | None = None
    maximum_positions: Annotated[int, Field(ge=1, le=100)] | None = None
    maximum_leverage: Annotated[Decimal, Field(gt=0, le=1000)] | None = None


def _draft_row(db: Session) -> RiskRow | None:
    owner = get_or_create_owner(db)
    return db.scalar(select(RiskRow).where(RiskRow.user_id == owner.id, RiskRow.account_id.is_(None)))


@router.get("/risk")
def risk(db: Session = Depends(get_session)) -> dict:
    try:
        row = _draft_row(db)
    except Exception:  # noqa: BLE001 - DB unavailable: report, stay locked
        db.rollback()
        return RiskConfiguration().model_dump(mode="json") | {
            "enabled": False,
            "confirmed_by_owner_at": None,
            "status": "UNAVAILABLE",
        }
    base = RiskConfiguration() if row is None else RiskConfiguration(**{f: getattr(row, f) for f in RISK_FIELDS})
    return base.model_dump(mode="json") | {
        "enabled": False,
        "confirmed_by_owner_at": None,
        "status": "NOT_CONFIGURED" if row is None else "DRAFT",
    }


@router.put("/risk/draft")
def save_risk_draft(body: RiskDraftIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    row = _draft_row(db)
    before = None if row is None else {f: str(getattr(row, f)) for f in RISK_FIELDS}
    if row is None:
        row = RiskRow(user_id=owner.id)
        db.add(row)
    for f in RISK_FIELDS:
        setattr(row, f, getattr(body, f))
    row.enabled = False  # Phase 1: drafts never enable anything
    row.confirmed_by_owner_at = None
    db.add(
        AuditLog(
            user_id=owner.id,
            category="CONFIG",
            action="risk.draft.save",
            entity_type="risk_configuration",
            before=before,
            after=body.model_dump(mode="json"),
        )
    )
    db.commit()
    return risk(db)
