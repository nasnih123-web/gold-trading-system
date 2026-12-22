"""Owner-entered, broker-agnostic contract specifications (per symbol and per profile), explicit FX rates,
Iranian gold units, and the position-size calculator.

Verification states (KNOWN_ISSUES #21):
* USER_VERIFIED     - `confirm_verified: true` with every sizing/margin field and a named source (self-attestation);
* PROVIDER_VERIFIED - only via POST /instruments/{symbol}/spec/provider-verify, which reads the configured broker
                      connector and requires every sizing field to match exactly. No request can set it directly.
Cross-currency (KNOWN_ISSUES #14): when tick_value_currency differs from account_currency, a stored explicit FX rate
is required for sizing, for USER_VERIFIED, and for backtests with the saved spec. Without it: refused.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, ContractSpec, FxRate, User
from app.modules.connectors.registry import broker_for
from app.modules.instruments.contract import (
    GRAMS_PER_UNIT,
    REQUIRED_FOR_MARGIN,
    REQUIRED_FOR_SIZING,
    UNITS,
    Spec,
    UnitError,
    convert_units,
    dec_str,
    size_position,
)
from app.services import demo_data
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/instruments", tags=["instruments"])
fx_router = APIRouter(prefix="/fx-rates", tags=["fx"])
NonNeg = Annotated[Decimal | None, Field(default=None, ge=0)]
Currency = Annotated[str | None, Field(default=None, min_length=3, max_length=10, pattern=r"^[A-Z]{3,10}$")]
ProfileName = Annotated[str, Field(min_length=1, max_length=60)]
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
UNIT_FIELDS = ("grams_per_unit", "purity")
SWAP_FIELDS = ("swap_long", "swap_short")  # may be negative (a cost); per 1.0 volume per night
SYMBOLS = {i[0] for i in demo_data.INSTRUMENTS}
DEFAULT_UNIT = {"GOLD_18K": "GRAM", "MELTED_GOLD": "MESGHAL", "COIN": "COIN"}  # suggestion only, owner decides
CATEGORY = {i[0]: i[4] for i in demo_data.INSTRUMENTS}


class SpecIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_currency: Currency = None
    tick_value_currency: Currency = None
    unit: Literal["LOT", "GRAM", "MESGHAL", "COIN", "OUNCE"] = "LOT"
    grams_per_unit: NonNeg = None
    purity: Annotated[Decimal | None, Field(default=None, gt=0, le=1)] = None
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
    swap_long: Decimal | None = None
    swap_short: Decimal | None = None
    confirm_verified: bool = False
    source: str | None = Field(default=None, max_length=500)


def _get(db: Session, user_id: object, symbol: str, profile: str = "default") -> ContractSpec | None:
    return db.scalar(
        select(ContractSpec).where(ContractSpec.user_id == user_id, ContractSpec.symbol == symbol, ContractSpec.profile == profile)
    )


def fx_rate_for(db: Session, user_id: object, base: str | None, quote: str | None) -> FxRate | None:
    """Explicit rate converting `base` into `quote` (direct pair or the inverse of a stored pair)."""
    if not base or not quote or base == quote:
        return None
    direct = db.scalar(select(FxRate).where(FxRate.user_id == user_id, FxRate.base == base, FxRate.quote == quote))
    if direct:
        return direct
    inv = db.scalar(select(FxRate).where(FxRate.user_id == user_id, FxRate.base == quote, FxRate.quote == base))
    if inv and inv.rate:
        return FxRate(user_id=user_id, base=base, quote=quote, rate=Decimal(1) / inv.rate, source=f"inverse of {inv.source}",
                      origin=inv.origin, as_of=inv.as_of)
    return None


def to_spec(row: ContractSpec | None, db: Session | None = None) -> Spec:
    if row is None:
        return Spec()
    fx = fx_rate_for(db, row.user_id, row.tick_value_currency, row.account_currency) if db is not None else None
    return Spec(
        **{f: getattr(row, f) for f in SPEC_FIELDS + SWAP_FIELDS},
        verified=row.verification in ("USER_VERIFIED", "PROVIDER_VERIFIED"),
        verification=row.verification,
        unit=row.unit or "LOT",
        account_currency=row.account_currency,
        tick_value_currency=row.tick_value_currency,
        fx_rate=fx.rate if fx else None,
        fx_source=fx.source if fx else None,
    )


def _out(symbol: str, row: ContractSpec | None, db: Session | None = None, profile: str = "default") -> dict:
    spec = to_spec(row, db)
    return {
        "symbol": symbol,
        "profile": row.profile if row else profile,
        "account_id": str(row.account_id) if row and row.account_id else None,
        "exists": row is not None,
        "verification": row.verification if row else "UNVERIFIED",
        "source": row.source if row else None,
        "verified_at": row.verified_at.isoformat() if row and row.verified_at else None,
        "provider_source": row.provider_source if row else None,
        "provider_verified_at": row.provider_verified_at.isoformat() if row and row.provider_verified_at else None,
        "account_currency": row.account_currency if row else None,
        "tick_value_currency": row.tick_value_currency if row else None,
        "unit": row.unit if row else DEFAULT_UNIT.get(CATEGORY.get(symbol, ""), "LOT"),
        "unit_is_saved": row is not None,
        **{f: (dec_str(getattr(row, f)) if row is not None and getattr(row, f) is not None else None)
           for f in SPEC_FIELDS + UNIT_FIELDS + SWAP_FIELDS},
        "cross_currency": spec.cross_currency,
        "fx_rate": dec_str(spec.fx_rate) if spec.fx_rate else None,
        "conversion_missing": spec.conversion_missing(),
        "missing_for_sizing": spec.missing(REQUIRED_FOR_SIZING) + (["fx_rate"] if spec.conversion_missing() else []),
        "missing_for_margin": spec.missing(REQUIRED_FOR_MARGIN)
        + ([] if (spec.leverage or spec.margin_rate) else ["leverage|margin_rate"]),
    }


def _symbol(symbol: str) -> str:
    if symbol not in SYMBOLS:
        raise HTTPException(404, "unknown symbol")
    return symbol


def _audit(db: Session, user: User, action: str, entity_id: str, before: dict | None, after: dict | None) -> None:
    db.add(AuditLog(user_id=user.id, category="CONFIG", action=action, entity_type="contract_spec", entity_id=entity_id,
                    before=before, after=after))


@router.get("/specs")
def list_specs(profile: str = "default", db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    rows = {
        r.symbol: r
        for r in db.scalars(select(ContractSpec).where(ContractSpec.user_id == owner.id, ContractSpec.profile == profile))
    }
    return [_out(s[0], rows.get(s[0]), db, profile) for s in demo_data.INSTRUMENTS]


@router.get("/profiles")
def list_profiles(db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    out: dict[str, dict] = {"default": {"profile": "default", "symbols": []}}
    for r in db.scalars(select(ContractSpec).where(ContractSpec.user_id == owner.id).order_by(ContractSpec.profile)):
        out.setdefault(r.profile, {"profile": r.profile, "symbols": []})["symbols"].append(r.symbol)
    return list(out.values())


@router.get("/units")
def units() -> dict:
    return {
        "units": list(UNITS),
        "grams_per_unit": {k: dec_str(v) for k, v in GRAMS_PER_UNIT.items()},
        "notes": {
            "MESGHAL": "Iranian market mesghal, 4.608 g (override with grams_per_unit if your market/provider differs).",
            "COIN": "One coin. Its gold weight is not assumed: enter grams_per_unit from the mint's specification.",
            "LOT": "A broker lot of contract_size units (e.g. troy ounces for XAUUSD at most brokers - check yours).",
        },
    }


@router.get("/units/convert")
def convert(qty: Decimal, from_unit: str, to_unit: str, from_grams: Decimal | None = None, to_grams: Decimal | None = None) -> dict:
    try:
        val = convert_units(qty, from_unit.upper(), to_unit.upper(), from_grams, to_grams)
    except UnitError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"qty": dec_str(qty), "from": from_unit.upper(), "to": to_unit.upper(), "result": dec_str(val)}


@router.get("/{symbol}/spec")
def get_spec(symbol: str, profile: str = "default", db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    return _out(symbol, _get(db, owner.id, _symbol(symbol), profile), db, profile)


@router.put("/{symbol}/spec")
def put_spec(symbol: str, body: SpecIn, profile: ProfileName = "default", db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    _symbol(symbol)
    row = _get(db, owner.id, symbol, profile)
    before = _out(symbol, row, db, profile) if row else None
    if row is None:
        row = ContractSpec(user_id=owner.id, symbol=symbol, profile=profile)
        db.add(row)
    for f in SPEC_FIELDS + UNIT_FIELDS + SWAP_FIELDS:
        setattr(row, f, getattr(body, f))
    row.unit = body.unit
    row.account_currency = body.account_currency
    row.tick_value_currency = body.tick_value_currency
    row.source = body.source
    candidate = to_spec(row, db)
    complete = not candidate.missing(REQUIRED_FOR_SIZING + REQUIRED_FOR_MARGIN) and bool(row.leverage or row.margin_rate)
    if body.confirm_verified and not (complete and (body.source or "").strip()):
        db.rollback()
        raise HTTPException(422, "USER_VERIFIED needs every sizing and margin field plus the source you checked them against")
    if body.confirm_verified and candidate.conversion_missing():
        db.rollback()
        raise HTTPException(
            422,
            f"CURRENCY_CONVERSION_REQUIRED: tick value in {row.tick_value_currency}, account in {row.account_currency or '?'}; "
            "save an explicit FX rate (PUT /fx-rates) before confirming",
        )
    # Any save is a new owner statement: provider verification no longer applies to the edited values.
    row.verification = "USER_VERIFIED" if body.confirm_verified else "UNVERIFIED"
    row.verified_at = utcnow() if body.confirm_verified else None
    row.provider_verified_at = None
    row.provider_source = None
    db.flush()
    after = _out(symbol, row, db, profile)
    _audit(db, owner, "contract_spec.save", f"{symbol}@{profile}", before, after)
    db.commit()
    return after


@router.delete("/{symbol}/spec", status_code=204)
def delete_spec(symbol: str, profile: ProfileName = "default", db: Session = Depends(get_session)) -> None:
    owner = get_or_create_owner(db)
    row = _get(db, owner.id, _symbol(symbol), profile)
    if row is None:
        raise HTTPException(404, "no saved spec for this profile")
    _audit(db, owner, "contract_spec.delete", f"{symbol}@{profile}", _out(symbol, row, db, profile), None)
    db.delete(row)
    db.commit()


VERIFY_FIELDS = ("contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume")


@router.post("/{symbol}/spec/provider-verify")
def provider_verify(symbol: str, profile: ProfileName = "default", db: Session = Depends(get_session)) -> dict:
    """Cross-check the saved spec against the configured broker connector's own symbol specification."""
    owner = get_or_create_owner(db)
    row = _get(db, owner.id, _symbol(symbol), profile)
    if row is None:
        raise HTTPException(404, "save a spec for this profile first")
    broker = broker_for(db, owner)
    st = broker.status()
    if st.status != "CONNECTED":
        raise HTTPException(409, f"PROVIDER_NOT_CONFIGURED: broker connector is {st.status} ({st.detail})")
    from app.modules.connectors.mt5 import MT5Error

    try:
        theirs = broker.symbol_spec(symbol)
    except MT5Error as e:
        raise HTTPException(409, f"PROVIDER_ERROR: {e.code}: {e.message}") from e
    if not theirs:
        raise HTTPException(409, f"broker has no specification for {symbol}")
    mismatches = []
    for f in VERIFY_FIELDS:
        mine, other = getattr(row, f), theirs.get(f)
        if other is None or mine is None or Decimal(mine) != Decimal(other):
            mismatches.append({"field": f, "saved": dec_str(mine) if mine is not None else None,
                               "provider": dec_str(other) if other is not None else None})
    for f in ("account_currency", "tick_value_currency"):
        if theirs.get(f) and (getattr(row, f) or row.account_currency) != theirs.get(f):
            mismatches.append({"field": f, "saved": getattr(row, f), "provider": theirs.get(f)})
    before = _out(symbol, row, db, profile)
    if not mismatches:
        row.verification = "PROVIDER_VERIFIED"
        row.provider_verified_at = utcnow()
        row.provider_source = str(theirs.get("source") or broker.name)
    _audit(db, owner, "contract_spec.provider_verify", f"{symbol}@{profile}", before,
           {"mismatches": mismatches, "verification": row.verification})
    db.commit()
    return {"verification": row.verification, "mismatches": mismatches, "provider": broker.name, "spec": _out(symbol, row, db, profile)}


class SizeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equity: Annotated[Decimal, Field(gt=0)]
    entry: Annotated[Decimal, Field(gt=0)]
    stop: Annotated[Decimal, Field(gt=0)]
    risk_pct: Annotated[Decimal, Field(gt=0, le=100)]
    include_costs: bool = True


@router.post("/{symbol}/position-size")
def position_size(symbol: str, body: SizeIn, profile: str = "default", db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    row = _get(db, owner.id, _symbol(symbol), profile)
    spec = to_spec(row, db)
    q_ccy = next((i[5] for i in demo_data.INSTRUMENTS if i[0] == symbol), None)
    acc_ccy = spec.account_currency
    nfx: Decimal | None = None
    known = bool(q_ccy and acc_ccy)
    if known:
        if q_ccy == acc_ccy:
            nfx = Decimal(1)
        else:
            r = fx_rate_for(db, owner.id, q_ccy, acc_ccy)
            nfx = Decimal(r.rate) if r else None
    res = size_position(spec, body.equity, body.entry, body.stop, body.risk_pct, body.include_costs, nfx, known)
    return {"symbol": symbol, "profile": profile, "computed_at": datetime.now(UTC).isoformat(), **res.as_json()}


# ------------------------------------------------------------------------------------------- FX rates
class FxIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base: Annotated[str, Field(pattern=r"^[A-Z]{3,10}$")]
    quote: Annotated[str, Field(pattern=r"^[A-Z]{3,10}$")]
    rate: Annotated[Decimal, Field(gt=0)]
    source: Annotated[str, Field(min_length=3, max_length=500)]
    as_of: datetime | None = None


def _fx_out(r: FxRate) -> dict:
    return {"id": str(r.id) if r.id else None, "base": r.base, "quote": r.quote, "rate": dec_str(r.rate), "source": r.source,
            "origin": r.origin, "as_of": r.as_of.isoformat()}


@fx_router.get("")
def list_fx(db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    return [_fx_out(r) for r in db.scalars(select(FxRate).where(FxRate.user_id == owner.id).order_by(FxRate.base, FxRate.quote))]


@fx_router.put("")
def put_fx(body: FxIn, db: Session = Depends(get_session)) -> dict:
    if body.base == body.quote:
        raise HTTPException(422, "base and quote must differ")
    owner = get_or_create_owner(db)
    row = db.scalar(select(FxRate).where(FxRate.user_id == owner.id, FxRate.base == body.base, FxRate.quote == body.quote))
    before = _fx_out(row) if row else None
    if row is None:
        row = FxRate(user_id=owner.id, base=body.base, quote=body.quote, rate=body.rate, source=body.source, as_of=utcnow())
        db.add(row)
    row.rate, row.source, row.origin = body.rate, body.source, "USER_ENTERED"
    row.as_of = body.as_of or utcnow()
    db.flush()
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="fx_rate.save", entity_type="fx_rate",
                    entity_id=f"{body.base}{body.quote}", before=before, after=_fx_out(row)))
    db.commit()
    return _fx_out(row)


@fx_router.delete("/{base}/{quote}", status_code=204)
def delete_fx(base: str, quote: str, db: Session = Depends(get_session)) -> None:
    owner = get_or_create_owner(db)
    row = db.scalar(select(FxRate).where(FxRate.user_id == owner.id, FxRate.base == base, FxRate.quote == quote))
    if row is None:
        raise HTTPException(404, "rate not found")
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="fx_rate.delete", entity_type="fx_rate",
                    entity_id=f"{base}{quote}", before=_fx_out(row)))
    db.delete(row)
    db.commit()
