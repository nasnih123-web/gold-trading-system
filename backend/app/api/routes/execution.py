"""Accounts, ledger, paper orders/positions, emergency control, reconciliation, signals. See app/services/trading.py."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, LedgerEntry, Order, Position, TradingAccount, TradingSignal, User
from app.modules.instruments.contract import dec_str
from app.services import risk_engine as R
from app.services import trading as T
from app.services.owner import get_or_create_owner

router = APIRouter(tags=["execution (paper)"])
Money = Annotated[Decimal, Field(gt=0)]


def _err(e: T.TradingError) -> JSONResponse:
    return JSONResponse(status_code=e.http, content={"error": e.code, "detail": e.message, **e.data})


# ---------------------------------------------------------------------------------------------- accounts
class AccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alias: str = Field(min_length=1, max_length=80)
    account_type: Literal["PAPER", "MANUAL", "MT5_DEMO", "MT5_LIVE", "IRAN_PLATFORM"]
    currency: str = Field(pattern=r"^[A-Z]{3,10}$")
    broker: str | None = Field(default=None, max_length=120)
    account_number_masked: str | None = Field(default=None, max_length=40)
    initial_balance: Money | None = None  # PAPER only: virtual starting balance


def account_out(db: Session, a: TradingAccount) -> dict:
    """Balance, unrealized P&L and equity from the unified equity model (risk_engine.equity_snapshot). When an open
    position cannot be priced from a VALID quote and a complete spec, equity is null and equity_status=UNVERIFIED."""
    user = db.get(User, a.user_id) or get_or_create_owner(db)
    snap = R.equity_snapshot(db, user, a, R.risk_config(db, user))
    j = snap.as_json()
    return {"id": str(a.id), "alias": a.alias, "account_type": a.account_type, "currency": a.currency, "broker": a.broker,
            "account_number_masked": a.account_number_masked, "archived": a.archived, "balance": dec_str(snap.balance),
            "unrealized_pnl": j["unrealized_pnl"], "equity": j["equity"], "equity_status": snap.status,
            "equity_as_of": j["as_of"], "equity_problems": snap.problems, "used_margin": j["used_margin"],
            "free_margin": j["free_margin"], "open_positions": snap.open_positions,
            "provenance": j["provenance"], "demo_derived": j["demo_derived"], "price_sources": j["price_sources"],
            "provenance_warning": j["provenance_warning"],
            "connection": "SIMULATED" if a.account_type == "PAPER" else ("MANUAL" if a.account_type == "MANUAL" else "NOT_CONFIGURED"),
            "data_source": "PAPER" if a.account_type == "PAPER" else "MANUAL", "created_at": a.created_at.isoformat()}


@router.get("/accounts")
def list_accounts(include_archived: bool = False, db: Session = Depends(get_session)) -> list[dict]:
    user = get_or_create_owner(db)
    q = select(TradingAccount).where(TradingAccount.user_id == user.id)
    if not include_archived:
        q = q.where(TradingAccount.archived.is_(False))
    return [account_out(db, a) for a in db.scalars(q.order_by(TradingAccount.created_at))]


@router.post("/accounts", status_code=201)
def create_account(body: AccountIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    if body.initial_balance is not None and body.account_type != "PAPER":
        raise HTTPException(422, "initial_balance is only for PAPER accounts; record real deposits in the ledger")
    a = TradingAccount(user_id=user.id, alias=body.alias, account_type=body.account_type, currency=body.currency,
                       broker=body.broker, account_number_masked=body.account_number_masked)
    db.add(a)
    db.flush()
    if body.account_type == "PAPER" and body.initial_balance:
        db.add(LedgerEntry(account_id=a.id, entry_type="DEPOSIT", amount=body.initial_balance, currency=a.currency,
                           data_source="PAPER", verification="UNVERIFIED", reference="virtual starting balance",
                           note="paper money - not real"))
    db.add(AuditLog(user_id=user.id, category="CONFIG", action="account.create", entity_type="trading_account", entity_id=str(a.id),
                    after={"alias": a.alias, "type": a.account_type}))
    db.commit()
    return account_out(db, a)


@router.post("/accounts/{account_id}/archive")
def archive_account(account_id: UUID, archived: bool = True, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    try:
        a = T.get_account(db, user, account_id)
    except T.TradingError as e:
        raise HTTPException(e.http, e.message) from e
    a.archived = archived
    db.commit()
    return account_out(db, a)


class LedgerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entry_type: Literal["DEPOSIT", "WITHDRAWAL", "ADJUSTMENT"]
    amount: Money  # positive; WITHDRAWAL is stored negative
    occurred_at: datetime | None = None
    reference: str | None = Field(default=None, max_length=120)
    payment_method: str | None = Field(default=None, max_length=60)
    provider: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=1000)
    negative: bool = False  # ADJUSTMENT direction


def ledger_out(e: LedgerEntry) -> dict:
    return {"id": str(e.id), "account_id": str(e.account_id), "occurred_at": e.occurred_at.isoformat(), "entry_type": e.entry_type,
            "amount": dec_str(e.amount), "currency": e.currency, "data_source": e.data_source, "verification": e.verification,
            "reference": e.reference, "payment_method": e.payment_method, "provider": e.provider, "note": e.note}


@router.get("/ledger")
def ledger(account_id: UUID | None = None, entry_type: str | None = None, db: Session = Depends(get_session)) -> list[dict]:
    user = get_or_create_owner(db)
    q = select(LedgerEntry).join(TradingAccount, LedgerEntry.account_id == TradingAccount.id).where(TradingAccount.user_id == user.id)
    if account_id:
        q = q.where(LedgerEntry.account_id == account_id)
    if entry_type:
        q = q.where(LedgerEntry.entry_type == entry_type)
    return [ledger_out(e) for e in db.scalars(q.order_by(LedgerEntry.occurred_at.desc()).limit(1000))]


@router.post("/accounts/{account_id}/ledger", status_code=201)
def add_ledger(account_id: UUID, body: LedgerIn, db: Session = Depends(get_session)) -> dict:
    """Records a deposit/withdrawal/adjustment the owner made elsewhere. The software moves no money."""
    user = get_or_create_owner(db)
    try:
        a = T.get_account(db, user, account_id)
    except T.TradingError as e:
        raise HTTPException(e.http, e.message) from e
    amt = body.amount
    if body.entry_type == "WITHDRAWAL" or (body.entry_type == "ADJUSTMENT" and body.negative):
        amt = -amt
    paper = a.account_type == "PAPER"
    entry = LedgerEntry(account_id=a.id, entry_type=body.entry_type, amount=amt, currency=a.currency,
                    occurred_at=body.occurred_at or utcnow(), data_source="PAPER" if paper else "MANUAL",
                    verification="UNVERIFIED" if paper else "MANUALLY_ENTERED", reference=body.reference,
                    payment_method=body.payment_method, provider=body.provider, note=body.note)
    db.add(entry)
    R.apply_cash_flow(db, a, amt)  # deposits/withdrawals move the drawdown reference levels, they are not P&L
    db.add(AuditLog(user_id=user.id, category="CONFIG", action="ledger.add", entity_type="ledger_entry", entity_id=str(a.id),
                    after={"type": body.entry_type, "amount": str(amt)}))
    db.commit()
    return ledger_out(entry)


@router.post("/ledger/{entry_id}/confirm")
def confirm_ledger(entry_id: UUID, db: Session = Depends(get_session)) -> dict:
    """Owner marks a manually entered record as checked against the broker statement (CONFIRMED by owner)."""
    user = get_or_create_owner(db)
    e = db.get(LedgerEntry, entry_id)
    acc = db.get(TradingAccount, e.account_id) if e else None
    if e is None or acc is None or acc.user_id != user.id:
        raise HTTPException(404, "entry not found")
    if e.data_source != "MANUAL":
        raise HTTPException(409, "only manually entered records can be confirmed")
    e.verification = "CONFIRMED"
    db.commit()
    return ledger_out(e)


# ---------------------------------------------------------------------------------------------- orders / positions
class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: UUID
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: Literal["MARKET", "LIMIT", "STOP"] = "MARKET"
    volume: Money
    price: Money | None = None
    stop_loss: Money | None = None
    take_profit: Money | None = None
    idempotency_key: str = Field(min_length=8, max_length=80)
    strategy_id: UUID | None = None


@router.post("/execution/orders")
def place(body: OrderIn, db: Session = Depends(get_session)):  # type: ignore[no-untyped-def]
    from sqlalchemy.exc import OperationalError

    user = get_or_create_owner(db)
    try:
        return T.place_order(db, user, T.OrderRequest(**body.model_dump()))
    except T.TradingError as e:
        db.rollback()
        return _err(e)
    except OperationalError:  # e.g. SQLite busy after the lock timeout: nothing was written; the same key is safe to retry
        db.rollback()
        return JSONResponse(status_code=503, content={"error": "BUSY", "detail": "database busy; retry with the same idempotency key"})


@router.get("/execution/orders")
def orders(account_id: UUID | None = None, status: str | None = None, db: Session = Depends(get_session)) -> list[dict]:
    user = get_or_create_owner(db)
    q = select(Order).join(TradingAccount, Order.account_id == TradingAccount.id).where(TradingAccount.user_id == user.id)
    if account_id:
        q = q.where(Order.account_id == account_id)
    if status:
        q = q.where(Order.status == status)
    return [T.order_out(o) for o in db.scalars(q.order_by(Order.created_at.desc()).limit(500))]


@router.post("/execution/orders/{order_id}/cancel")
def cancel(order_id: UUID, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    o = db.get(Order, order_id)
    acc = db.get(TradingAccount, o.account_id) if o else None
    if o is None or acc is None or acc.user_id != user.id:
        raise HTTPException(404, "order not found")
    if o.status != "PENDING" or not T.cancel_order(db, user, o):
        db.rollback()
        db.refresh(o)
        raise HTTPException(409, f"order is {o.status}")
    return T.order_out(o)


@router.get("/execution/positions")
def positions(status: Literal["OPEN", "CLOSED", "ALL"] = "OPEN", account_id: UUID | None = None,
              db: Session = Depends(get_session)) -> list[dict]:
    user = get_or_create_owner(db)
    q = select(Position, TradingAccount).join(TradingAccount, Position.account_id == TradingAccount.id).where(
        TradingAccount.user_id == user.id)
    if status != "ALL":
        q = q.where(Position.status == status)
    if account_id:
        q = q.where(Position.account_id == account_id)
    rows = db.execute(q.order_by(Position.opened_at.desc()).limit(500)).all()
    return [T.position_out(db, user, p, a) | {"account_alias": a.alias} for p, a in rows]


class ModifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stop_loss: Money | None = None
    take_profit: Money | None = None
    note: str | None = Field(default=None, max_length=1000)


def _own_position(db: Session, position_id: UUID) -> tuple[Position, TradingAccount]:
    user = get_or_create_owner(db)
    p = db.get(Position, position_id)
    a = db.get(TradingAccount, p.account_id) if p else None
    if p is None or a is None or a.user_id != user.id:
        raise HTTPException(404, "position not found")
    return p, a


@router.put("/execution/positions/{position_id}")
def modify(position_id: UUID, body: ModifyIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    p, a = _own_position(db, position_id)
    if p.status != "OPEN":
        raise HTTPException(409, "position is closed")
    try:
        T._validate_levels(p.side, p.entry_price, body.stop_loss, body.take_profit)
    except T.TradingError as e:
        raise HTTPException(e.http, e.message) from e
    p.stop_loss, p.take_profit = body.stop_loss, body.take_profit
    if body.note is not None:
        p.note = body.note
    db.add(AuditLog(user_id=user.id, category="TRADING", action="position.modify", entity_type="position", entity_id=str(p.id),
                    after=body.model_dump(mode="json")))
    db.commit()
    return T.position_out(db, user, p, a)


@router.post("/execution/positions/{position_id}/close")
def close(position_id: UUID, db: Session = Depends(get_session)):  # type: ignore[no-untyped-def]
    user = get_or_create_owner(db)
    p, a = _own_position(db, position_id)
    try:
        return T.close_position(db, user, a, p, "MANUAL")
    except T.TradingError as e:
        db.rollback()
        return _err(e)


@router.post("/execution/process")
def process(db: Session = Depends(get_session)) -> dict:
    return T.process_market(db, get_or_create_owner(db))


@router.get("/execution/status")
def status_(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    return {"live": T.live_status(db, user), "emergency": T.emergency_state(db, user)}


@router.post("/execution/emergency/{action}")
def emergency(action: Literal["stop-new-trades", "resume", "cancel-pending", "close-all"], db: Session = Depends(get_session)):  # type: ignore[no-untyped-def]
    try:
        return T.emergency(db, get_or_create_owner(db), action)
    except T.TradingError as e:
        db.rollback()
        return _err(e)


@router.get("/accounts/{account_id}/reconcile")
def reconcile(account_id: UUID, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    try:
        return T.reconcile(db, user, T.get_account(db, user, account_id))
    except T.TradingError as e:
        raise HTTPException(e.http, e.message) from e


@router.get("/portfolio/summary")
def portfolio(db: Session = Depends(get_session)) -> dict:
    """Totals over the user's PAPER and MANUAL accounts, per currency. Empty when no account exists (honest empty)."""
    user = get_or_create_owner(db)
    accs = list(db.scalars(select(TradingAccount).where(TradingAccount.user_id == user.id, TradingAccount.archived.is_(False))))
    per: dict[str, dict] = {}
    for a in accs:
        o = account_out(db, a)
        cur = per.setdefault(a.currency, {"currency": a.currency, "balance": Decimal(0), "equity": Decimal(0), "unrealized_pnl": Decimal(0),
                                          "accounts": 0, "open_positions": 0, "realized_today": Decimal(0),
                                          "equity_status": "VALID", "demo_derived": False, "price_sources": []})
        cur["balance"] += Decimal(o["balance"])
        cur["price_sources"] = sorted(set(cur["price_sources"]) | set(o["price_sources"]))
        cur["demo_derived"] = cur["demo_derived"] or o["demo_derived"]  # one DEMO-priced account makes the total DEMO
        if o["equity"] is None or cur["equity"] is None:  # one unverifiable account makes the currency total unverifiable
            cur["equity"] = cur["unrealized_pnl"] = None
            cur["equity_status"] = "UNVERIFIED"
        else:
            cur["equity"] += Decimal(o["equity"])
            cur["unrealized_pnl"] += Decimal(o["unrealized_pnl"])
        cur["accounts"] += 1
        cur["open_positions"] += o["open_positions"]
    for v in per.values():
        for k in ("balance", "equity", "unrealized_pnl", "realized_today"):
            v[k] = dec_str(v[k]) if v[k] is not None else None
        v["provenance"] = R.provenance_of(v["price_sources"])
        v["provenance_warning"] = R.DEMO_WARNING if v["demo_derived"] else None
    return {"accounts": len(accs), "by_currency": list(per.values()),
            "data_sources": sorted({"PAPER" if a.account_type == "PAPER" else "MANUAL" for a in accs})}


# ---------------------------------------------------------------------------------------------- signals
class ScanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_version_id: UUID
    symbol: str = "XAUUSD"
    timeframe: Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] = "H1"
    data_source: Literal["DEMO", "DATASET"] = "DEMO"
    dataset_id: UUID | None = None
    bars: Annotated[int, Field(ge=50, le=20_000)] = 500
    store: bool = True


@router.post("/signals/scan")
def scan(body: ScanIn, db: Session = Depends(get_session)) -> dict:
    from app.api.routes.backtests import _demo_candles
    from app.api.routes.datasets import get_owned, load_candles
    from app.services.signals import scan as do_scan

    user = get_or_create_owner(db)
    from app.services.ownership import NotOwned, owned_version

    try:  # owned through its strategy; another tenant's version is answered 404 (review B1)
        v = owned_version(db, user, body.strategy_version_id)
    except NotOwned as exc:
        raise HTTPException(404, "strategy version not found") from exc
    if body.data_source == "DATASET":
        if not body.dataset_id:
            raise HTTPException(422, "dataset_id required")
        ds = get_owned(db, body.dataset_id)
        if ds.symbol != body.symbol or ds.timeframe != body.timeframe:
            raise HTTPException(422, "dataset symbol/timeframe mismatch")
        candles, dc = load_candles(db, ds), ds.data_class
    else:
        candles, dc = _demo_candles(body.symbol, body.timeframe, body.bars), "DEMO"
    return do_scan(db, user, v, body.symbol, body.timeframe, candles, dc, body.store)


@router.get("/signals")
def list_signals(limit: int = 100, db: Session = Depends(get_session)) -> list[dict]:
    from app.models import Instrument, Strategy

    user = get_or_create_owner(db)
    rows = db.execute(
        select(TradingSignal, Strategy.name, Instrument.symbol)
        .join(Strategy, TradingSignal.strategy_id == Strategy.id)
        .join(Instrument, TradingSignal.instrument_id == Instrument.id)
        .where(Strategy.user_id == user.id)
        .order_by(TradingSignal.timestamp.desc())
        .limit(min(limit, 500))
    ).all()
    return [{"id": str(s.id), "strategy": name, "strategy_id": str(s.strategy_id), "symbol": sym, "timeframe": s.timeframe,
             "direction": s.direction, "entry_price": dec_str(s.entry_price) if s.entry_price is not None else None,
             "stop_loss": dec_str(s.stop_loss) if s.stop_loss is not None else None,
             "take_profit": dec_str(s.take_profit) if s.take_profit is not None else None, "bar_time": s.timestamp.isoformat(),
             "expiration": s.expiration.isoformat() if s.expiration else None, "reasons": s.reasons, "data_class": s.data_class}
            for s, name, sym in rows]
