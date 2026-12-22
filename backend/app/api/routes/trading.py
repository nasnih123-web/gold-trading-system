"""Trading lock, live-order endpoint (always refused in this build) and the owner's risk policy.

Paper trading lives in app/api/routes/execution.py. No route here or anywhere calls a broker.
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
def lock(db: Session = Depends(get_session)) -> TradingLock:
    from app.services.trading import live_status

    st = live_status(db, get_or_create_owner(db))
    return TradingLock(locked=True, reasons=st["reasons"])


@router.post("/orders")
def place_order() -> JSONResponse:
    """LIVE order endpoint: always 423 in this build (no live adapter). Paper orders: POST /execution/orders."""
    return _locked()


RISK_FIELDS = (
    "risk_per_trade",
    "daily_loss_limit",
    "weekly_loss_limit",
    "monthly_loss_limit",
    "maximum_drawdown",
    "aggregate_risk_limit",
    "maximum_positions",
    "maximum_leverage",
    "consecutive_loss_limit",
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
    consecutive_loss_limit: Annotated[int, Field(ge=1, le=100)] | None = None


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
    base = (RiskConfiguration() if row is None
            else RiskConfiguration(**{f: getattr(row, f) for f in RISK_FIELDS if f != "consecutive_loss_limit"}))
    confirmed = row is not None and row.confirmed_by_owner_at is not None
    return base.model_dump(mode="json") | {
        "consecutive_loss_limit": row.consecutive_loss_limit if row else None,
        "enabled": bool(row and row.enabled),
        "confirmed_by_owner_at": row.confirmed_by_owner_at.isoformat() if confirmed and row and row.confirmed_by_owner_at else None,
        "status": "NOT_CONFIGURED" if row is None else ("CONFIRMED" if confirmed else "DRAFT"),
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
    row.enabled = False  # saving a draft always drops a previous confirmation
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


REQUIRED_TO_CONFIRM = ("risk_per_trade", "daily_loss_limit", "maximum_drawdown", "maximum_positions")


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool
    phrase: str  # must be exactly "I CONFIRM THESE RISK LIMITS"


@router.post("/risk/confirm")
def confirm_risk(body: ConfirmIn, db: Session = Depends(get_session)) -> dict:
    """The owner confirms the saved draft. This activates the risk policy gate for paper trading and is one of the
    preconditions for live trading - it does not enable live trading by itself."""
    from fastapi import HTTPException

    from app.core.security import require_admin
    from app.database.base import utcnow

    require_admin()
    if not body.confirm or body.phrase.strip() != "I CONFIRM THESE RISK LIMITS":
        raise HTTPException(422, 'type the phrase "I CONFIRM THESE RISK LIMITS" to confirm')
    owner = get_or_create_owner(db)
    row = _draft_row(db)
    missing = [f for f in REQUIRED_TO_CONFIRM if row is None or getattr(row, f) is None]
    if missing:
        raise HTTPException(422, f"set these limits before confirming: {', '.join(missing)}")
    assert row is not None
    row.confirmed_by_owner_at = utcnow()
    row.enabled = True
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="risk.confirm", entity_type="risk_configuration",
                    after={f: str(getattr(row, f)) for f in RISK_FIELDS}))
    db.commit()
    return risk(db)
