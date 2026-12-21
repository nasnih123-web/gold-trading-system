"""Owner-entered, broker-agnostic contract specifications and the position-size calculator.

No broker is contacted. A specification is VERIFIED only when the owner confirms it and names the source.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, ContractSpec
from app.modules.instruments.contract import REQUIRED_FOR_MARGIN, REQUIRED_FOR_SIZING, Spec, dec_str, size_position
from app.services import demo_data
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/instruments", tags=["instruments"])
NonNeg = Annotated[Decimal | None, Field(default=None, ge=0)]
SPEC_FIELDS = (
    "contract_size",
    "tick_size",
    "tick_value",
    "min_volume",
    "volume_step",
    "max_volume",
    "leverage",
    "margin_rate",
    "spread",
    "commission_per_lot_side",
)
SYMBOLS = {i[0] for i in demo_data.INSTRUMENTS}


class SpecIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_currency: str | None = Field(default=None, max_length=10)
    contract_size: NonNeg = None
    tick_size: NonNeg = None
    tick_value: NonNeg = None
    min_volume: NonNeg = None
    volume_step: NonNeg = None
    max_volume: NonNeg = None
    leverage: NonNeg = None
    margin_rate: Annotated[Decimal | None, Field(default=None, ge=0, le=1)] = None
    spread: NonNeg = None
    commission_per_lot_side: NonNeg = None
    confirm_verified: bool = False
    source: str | None = Field(default=None, max_length=500)


def _get(db: Session, user_id: object, symbol: str) -> ContractSpec | None:
    return db.scalar(select(ContractSpec).where(ContractSpec.user_id == user_id, ContractSpec.symbol == symbol))


def to_spec(row: ContractSpec | None) -> Spec:
    if row is None:
        return Spec()
    return Spec(**{f: getattr(row, f) for f in SPEC_FIELDS}, verified=row.verification == "VERIFIED")


def _out(symbol: str, row: ContractSpec | None) -> dict:
    spec = to_spec(row)
    return {
        "symbol": symbol,
        "exists": row is not None,
        "verification": row.verification if row else "UNVERIFIED",
        "source": row.source if row else None,
        "verified_at": row.verified_at.isoformat() if row and row.verified_at else None,
        "account_currency": row.account_currency if row else None,
        **{f: (dec_str(getattr(row, f)) if row is not None and getattr(row, f) is not None else None) for f in SPEC_FIELDS},
        "missing_for_sizing": spec.missing(REQUIRED_FOR_SIZING),
        "missing_for_margin": spec.missing(REQUIRED_FOR_MARGIN)
        + ([] if (spec.leverage or spec.margin_rate) else ["leverage|margin_rate"]),
    }


def _symbol(symbol: str) -> str:
    if symbol not in SYMBOLS:
        raise HTTPException(404, "unknown symbol")
    return symbol


@router.get("/specs")
def list_specs(db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    rows = {r.symbol: r for r in db.scalars(select(ContractSpec).where(ContractSpec.user_id == owner.id))}
    return [_out(s[0], rows.get(s[0])) for s in demo_data.INSTRUMENTS]


@router.get("/{symbol}/spec")
def get_spec(symbol: str, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    return _out(symbol, _get(db, owner.id, _symbol(symbol)))


@router.put("/{symbol}/spec")
def put_spec(symbol: str, body: SpecIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    _symbol(symbol)
    row = _get(db, owner.id, symbol)
    before = _out(symbol, row) if row else None
    if row is None:
        row = ContractSpec(user_id=owner.id, symbol=symbol)
        db.add(row)
    for f in SPEC_FIELDS:
        setattr(row, f, getattr(body, f))
    row.account_currency = body.account_currency
    row.source = body.source
    candidate = to_spec(row)
    complete = not candidate.missing(REQUIRED_FOR_SIZING + REQUIRED_FOR_MARGIN) and bool(row.leverage or row.margin_rate)
    if body.confirm_verified and not (complete and (body.source or "").strip()):
        raise HTTPException(422, "VERIFIED needs every sizing and margin field plus the source you checked them against")
    row.verification = "VERIFIED" if body.confirm_verified else "UNVERIFIED"
    row.verified_at = utcnow() if body.confirm_verified else None
    db.flush()
    after = _out(symbol, row)
    db.add(
        AuditLog(
            user_id=owner.id,
            category="CONFIG",
            action="contract_spec.save",
            entity_type="contract_spec",
            entity_id=symbol,
            before=before,
            after=after,
        )
    )
    db.commit()
    return after


class SizeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equity: Annotated[Decimal, Field(gt=0)]
    entry: Annotated[Decimal, Field(gt=0)]
    stop: Annotated[Decimal, Field(gt=0)]
    risk_pct: Annotated[Decimal, Field(gt=0, le=100)]
    include_costs: bool = True


@router.post("/{symbol}/position-size")
def position_size(symbol: str, body: SizeIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    row = _get(db, owner.id, _symbol(symbol))
    res = size_position(to_spec(row), body.equity, body.entry, body.stop, body.risk_pct, body.include_costs)
    return {"symbol": symbol, "computed_at": datetime.now(UTC).isoformat(), **res.as_json()}
