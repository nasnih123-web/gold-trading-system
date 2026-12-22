"""Execution service: paper trading, idempotent orders, risk policy gate, emergency stop, reconciliation, live gate.

Safety model
* Only PAPER accounts are ever filled, by simulation against the current quote (MANUAL or labelled DEMO).
* LIVE is locked in this build: `live_status()` always reports locked, with every reason that applies. Even when the
  owner enables live trading in Settings, has confirmed risk limits and a broker connector is connected, the last
  reason remains LIVE_ADAPTER_NOT_INCLUDED - there is no code that sends an order to a broker.
* Every order needs an idempotency key. The same key with the same request returns the original order; the same key
  with a different request is rejected (409). Orders are never silently retried.
* Gates run in this order: emergency stop -> idempotency -> instrument/spec -> risk policy -> mode (paper/live).
* P&L needs a complete contract spec for the symbol (profile "default" or the account's profile). Nothing is guessed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models import AuditLog, ContractSpec, Instrument, LedgerEntry, Order, Position, RiskConfiguration, TradingAccount, User
from app.modules.connectors.registry import broker_for
from app.modules.instruments.contract import REQUIRED_FOR_SIZING, Spec, dec_str
from app.services import demo_data
from app.services.notify import notify
from app.services.quotes import quote
from app.services.settings_store import get_setting, set_setting

D = Decimal


class TradingError(Exception):
    def __init__(self, code: str, message: str, http: int = 422, data: dict | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.http, self.data = code, message, http, data or {}


# ---------------------------------------------------------------------------------------------- helpers
def ensure_instrument(db: Session, symbol: str) -> Instrument:
    iid = demo_data.instrument_id(symbol)
    inst = db.get(Instrument, iid)
    if inst is None:
        row = next((r for r in demo_data.INSTRUMENTS if r[0] == symbol), None)
        if row is None:
            raise TradingError("UNKNOWN_SYMBOL", f"unknown symbol {symbol}", 404)
        sym, en, _fa, market, cat, q, b, _ = row
        inst = Instrument(id=iid, symbol=sym, name=en, market=market, category=cat, quote_currency=q, base_currency=b,
                          source_metadata={"origin": "catalog"})
        db.add(inst)
        db.flush()
    return inst


def spec_for(db: Session, user: User, symbol: str, account: TradingAccount | None = None) -> Spec:
    from app.api.routes.instruments import to_spec

    profiles = []
    if account is not None:
        profiles.append(f"account:{account.id}")
    profiles.append("default")
    for prof in profiles:
        row = db.scalar(select(ContractSpec).where(ContractSpec.user_id == user.id, ContractSpec.symbol == symbol,
                                                   ContractSpec.profile == prof))
        if row is not None:
            return to_spec(row, db)
    return Spec()


def balance(db: Session, account: TradingAccount) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.account_id == account.id)) or D(0)


def _vpu(spec: Spec) -> Decimal:
    missing = spec.missing(REQUIRED_FOR_SIZING)
    if missing:
        raise TradingError("INCOMPLETE_SPEC", f"contract spec incomplete ({', '.join(missing)}): P&L cannot be computed")
    if spec.conversion_missing():
        raise TradingError("CURRENCY_CONVERSION_REQUIRED", "tick value and account currencies differ and no explicit FX rate is saved")
    return spec.value_per_price_unit()


def unrealized(db: Session, user: User, pos: Position, account: TradingAccount) -> Decimal | None:
    q = quote(db, user, pos.symbol)
    if q is None:
        return None
    try:
        vpu = _vpu(spec_for(db, user, pos.symbol, account))
    except TradingError:
        return None
    px = D(q["bid"]) if pos.side == "BUY" else D(q["ask"])
    sign = 1 if pos.side == "BUY" else -1
    return ((px - pos.entry_price) * sign * pos.volume * vpu).quantize(D("0.01"))


def get_account(db: Session, user: User, account_id: UUID) -> TradingAccount:
    acc = db.get(TradingAccount, account_id)
    if acc is None or acc.user_id != user.id:
        raise TradingError("NOT_FOUND", "account not found", 404)
    return acc


# ---------------------------------------------------------------------------------------------- live gate
def live_status(db: Session, user: User) -> dict[str, Any]:
    reasons = []
    requested = bool(get_setting(db, user, "live_trading_enabled", False))
    if not requested:
        reasons.append("LIVE_DISABLED: live trading is OFF (Settings -> Security -> Live trading).")
    risk = db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user.id, RiskConfiguration.account_id.is_(None)))
    if risk is None or risk.confirmed_by_owner_at is None:
        reasons.append("RISK_NOT_CONFIRMED: risk limits have not been confirmed by the owner.")
    st = broker_for(db, user).status()
    if st.status != "CONNECTED":
        reasons.append(f"NO_BROKER: broker connector is {st.status}.")
    if emergency_state(db, user).get("stop_new_trades"):
        reasons.append("EMERGENCY_STOP: new trades are stopped.")
    reasons.append("LIVE_ADAPTER_NOT_INCLUDED: this build contains no live order adapter; only paper trading runs.")
    return {"locked": True, "live_requested": requested, "reasons": reasons, "paper_available": True}


# ---------------------------------------------------------------------------------------------- emergency
def emergency_state(db: Session, user: User) -> dict[str, Any]:
    return get_setting(db, user, "emergency", {}) or {}


def emergency(db: Session, user: User, action: str) -> dict[str, Any]:
    st = emergency_state(db, user)
    effect: dict[str, Any] = {"action": action}
    if action == "stop-new-trades":
        st = st | {"stop_new_trades": True, "since": utcnow().isoformat()}
        set_setting(db, user, "emergency", st)
        effect["stop_new_trades"] = True
    elif action == "resume":
        st = {"stop_new_trades": False}
        set_setting(db, user, "emergency", st)
        effect["stop_new_trades"] = False
    elif action == "cancel-pending":
        n = 0
        for o in list(db.scalars(select(Order).join(TradingAccount, Order.account_id == TradingAccount.id)
                                 .where(TradingAccount.user_id == user.id, Order.status == "PENDING"))):
            o.status, o.reason = "CANCELLED", "emergency cancel-pending"
            n += 1
        effect["cancelled_orders"] = n
    elif action == "close-all":
        closed = []
        for p in list(db.scalars(select(Position).join(TradingAccount, Position.account_id == TradingAccount.id)
                                 .where(TradingAccount.user_id == user.id, Position.status == "OPEN"))):
            acc = db.get(TradingAccount, p.account_id)
            assert acc is not None
            try:
                close_position(db, user, acc, p, "EMERGENCY_CLOSE", commit=False)
                closed.append(str(p.id))
            except TradingError as exc:
                effect.setdefault("errors", []).append({"position": str(p.id), "error": exc.message})
        effect["closed_positions"] = closed
    else:
        raise TradingError("BAD_ACTION", f"unknown emergency action {action}", 404)
    effect["live_effect"] = "none: no live broker adapter exists in this build"
    db.add(AuditLog(user_id=user.id, category="TRADING", action=f"emergency.{action}", entity_type="emergency", after=effect))
    notify(db, user, "EMERGENCY", f"Emergency: {action}", json.dumps({k: v for k, v in effect.items() if k != "live_effect"}),
           severity="critical")
    db.commit()
    return effect


# ---------------------------------------------------------------------------------------------- risk gate
@dataclass
class RiskCheck:
    ok: bool
    violations: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    risk_amount: Decimal | None = None


def risk_gate(db: Session, user: User, acc: TradingAccount, symbol: str, side: str, volume: Decimal, entry: Decimal,
              stop: Decimal | None, spec: Spec) -> RiskCheck:
    rc = RiskCheck(True)
    risk = db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user.id, RiskConfiguration.account_id.is_(None)))
    if risk is None:
        rc.notes.append("No risk limits saved: paper order allowed, live would be refused.")
        return rc
    eq = balance(db, acc)
    open_pos = list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "OPEN")))
    if risk.maximum_positions is not None and len(open_pos) >= risk.maximum_positions:
        rc.violations.append(f"MAX_POSITIONS: {len(open_pos)} open, limit {risk.maximum_positions}")
    if stop is not None and eq > 0:
        try:
            vpu = _vpu(spec)
            loss = abs(entry - stop) * volume * vpu + 2 * (spec.commission_per_lot_side or D(0)) * volume
            rc.risk_amount = loss.quantize(D("0.01"))
            pct = loss / eq * 100
            if risk.risk_per_trade is not None and pct > risk.risk_per_trade:
                rc.violations.append(f"RISK_PER_TRADE: {pct.quantize(D('0.01'))}% > limit {risk.risk_per_trade}%")
            if risk.aggregate_risk_limit is not None:
                agg = loss
                for p in open_pos:
                    if p.stop_loss is not None:
                        agg += abs(p.entry_price - p.stop_loss) * p.volume * vpu
                if agg / eq * 100 > risk.aggregate_risk_limit:
                    rc.violations.append(f"AGGREGATE_RISK: {(agg / eq * 100).quantize(D('0.01'))}% > limit {risk.aggregate_risk_limit}%")
        except TradingError as exc:
            rc.notes.append(exc.message)
    elif stop is None and risk.risk_per_trade is not None:
        rc.violations.append("NO_STOP_LOSS: risk per trade is limited, so every order needs a stop loss")
    now = utcnow()
    for label, days, lim in (("DAILY_LOSS", 1, risk.daily_loss_limit), ("WEEKLY_LOSS", 7, risk.weekly_loss_limit),
                             ("MONTHLY_LOSS", 30, risk.monthly_loss_limit)):
        if lim is None or eq <= 0:
            continue
        pnl = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
            LedgerEntry.account_id == acc.id, LedgerEntry.entry_type.in_(("TRADE_PNL", "COMMISSION")),
            LedgerEntry.occurred_at >= now - timedelta(days=days))) or D(0)
        if pnl < 0 and (-pnl) / (eq - pnl) * 100 >= lim:
            rc.violations.append(f"{label}_LIMIT: loss {(-pnl).quantize(D('0.01'))} reached the {lim}% limit")
    if risk.consecutive_loss_limit:
        last = list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "CLOSED")
                               .order_by(Position.closed_at.desc()).limit(risk.consecutive_loss_limit)))
        if len(last) == risk.consecutive_loss_limit and all((p.realized_pnl or 0) < 0 for p in last):
            rc.violations.append(f"CONSECUTIVE_LOSSES: last {risk.consecutive_loss_limit} trades lost")
    if risk.maximum_leverage is not None and spec.contract_size and eq > 0:
        notional = volume * spec.contract_size * entry
        if spec.cross_currency and spec.fx_rate:
            notional *= spec.fx_rate
        lev = notional / eq
        if lev > risk.maximum_leverage:
            rc.violations.append(f"MAX_LEVERAGE: effective {lev.quantize(D('0.01'))}x > limit {risk.maximum_leverage}x")
    rc.ok = not rc.violations
    return rc


# ---------------------------------------------------------------------------------------------- orders
@dataclass
class OrderRequest:
    account_id: UUID
    symbol: str
    side: str  # BUY | SELL
    order_type: str  # MARKET | LIMIT | STOP
    volume: Decimal
    idempotency_key: str
    price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    strategy_id: UUID | None = None

    def sha(self) -> str:
        d = {k: (str(v) if v is not None else None) for k, v in self.__dict__.items() if k != "idempotency_key"}
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def order_out(o: Order) -> dict[str, Any]:
    return {"id": str(o.id), "account_id": str(o.account_id), "symbol": o.symbol, "side": o.side, "order_type": o.order_type,
            "volume": dec_str(o.volume), "requested_price": dec_str(o.requested_price) if o.requested_price is not None else None,
            "executed_price": dec_str(o.executed_price) if o.executed_price is not None else None,
            "stop_loss": dec_str(o.stop_loss) if o.stop_loss is not None else None,
            "take_profit": dec_str(o.take_profit) if o.take_profit is not None else None, "status": o.status, "mode": o.mode,
            "reason": o.reason, "idempotency_key": o.idempotency_key, "position_id": str(o.position_id) if o.position_id else None,
            "created_at": o.created_at.isoformat(), "filled_at": o.filled_at.isoformat() if o.filled_at else None}


def position_out(db: Session, user: User, p: Position, acc: TradingAccount) -> dict[str, Any]:
    return {"id": str(p.id), "account_id": str(p.account_id), "symbol": p.symbol, "side": p.side, "volume": dec_str(p.volume),
            "entry_price": dec_str(p.entry_price), "stop_loss": dec_str(p.stop_loss) if p.stop_loss is not None else None,
            "take_profit": dec_str(p.take_profit) if p.take_profit is not None else None, "status": p.status, "mode": p.mode,
            "opened_at": p.opened_at.isoformat(), "closed_at": p.closed_at.isoformat() if p.closed_at else None,
            "close_price": dec_str(p.close_price) if p.close_price is not None else None,
            "realized_pnl": dec_str(p.realized_pnl) if p.realized_pnl is not None else None,
            "commission": dec_str(p.commission), "close_reason": p.close_reason,
            "unrealized_pnl": (str(unrealized(db, user, p, acc)) if p.status == "OPEN" and unrealized(db, user, p, acc) is not None
                               else None)}


def _validate_levels(side: str, entry: Decimal, sl: Decimal | None, tp: Decimal | None) -> None:
    if sl is not None and ((side == "BUY" and sl >= entry) or (side == "SELL" and sl <= entry)):
        raise TradingError("BAD_STOP", "stop loss must be below entry for BUY and above for SELL")
    if tp is not None and ((side == "BUY" and tp <= entry) or (side == "SELL" and tp >= entry)):
        raise TradingError("BAD_TARGET", "take profit must be above entry for BUY and below for SELL")


def place_order(db: Session, user: User, req: OrderRequest) -> dict[str, Any]:
    acc = get_account(db, user, req.account_id)
    # 1) emergency
    if emergency_state(db, user).get("stop_new_trades"):
        raise TradingError("EMERGENCY_STOP", "new trades are stopped (emergency). Resume first.", 423)
    # 2) idempotency
    existing = db.scalar(select(Order).where(Order.idempotency_key == req.idempotency_key))
    if existing is not None:
        if existing.request_sha256 == req.sha() and existing.account_id == acc.id:
            return {"order": order_out(existing), "idempotent_replay": True}
        raise TradingError("IDEMPOTENCY_CONFLICT", "this idempotency key was already used for a different order", 409)
    # 3) mode
    if acc.account_type != "PAPER":
        st = live_status(db, user)
        raise TradingError("LIVE_LOCKED", "live order refused", 423, {"reasons": st["reasons"]})
    inst = ensure_instrument(db, req.symbol)
    if req.volume <= 0:
        raise TradingError("BAD_VOLUME", "volume must be positive")
    spec = spec_for(db, user, req.symbol, acc)
    _vpu(spec)  # refuses incomplete specs / missing FX
    if spec.min_volume and req.volume < spec.min_volume:
        raise TradingError("BELOW_MIN_VOLUME", f"volume {req.volume} is below the minimum {spec.min_volume}; it is never upsized")
    if spec.volume_step and (req.volume / spec.volume_step) % 1 != 0:
        raise TradingError("BAD_VOLUME_STEP", f"volume must be a multiple of {spec.volume_step}")
    q = quote(db, user, req.symbol)
    if q is None:
        raise TradingError("NO_QUOTE", "no quote for this symbol")
    market_px = D(q["ask"]) if req.side == "BUY" else D(q["bid"])
    ref = market_px if req.order_type == "MARKET" else req.price
    if ref is None:
        raise TradingError("PRICE_REQUIRED", "LIMIT and STOP orders need a price")
    _validate_levels(req.side, ref, req.stop_loss, req.take_profit)
    # 4) risk policy
    rc = risk_gate(db, user, acc, req.symbol, req.side, req.volume, ref, req.stop_loss, spec)
    o = Order(account_id=acc.id, instrument_id=inst.id, side=req.side, order_type=req.order_type, volume=req.volume,
              requested_price=req.price, stop_loss=req.stop_loss, take_profit=req.take_profit, status="NEW",
              idempotency_key=req.idempotency_key, mode="PAPER", symbol=req.symbol, request_sha256=req.sha(),
              strategy_id=req.strategy_id)
    db.add(o)
    db.flush()
    if not rc.ok:
        o.status, o.reason = "REJECTED", "; ".join(rc.violations)
        db.add(AuditLog(user_id=user.id, category="TRADING", action="order.rejected", entity_type="order", entity_id=str(o.id),
                        after={"violations": rc.violations}))
        notify(db, user, "RISK", f"Order rejected by risk policy ({req.symbol})", o.reason, severity="warning")
        db.commit()
        return {"order": order_out(o), "risk": rc.__dict__ | {"risk_amount": str(rc.risk_amount) if rc.risk_amount else None},
                "price_source": q["data_quality"]}
    if req.order_type == "MARKET":
        _fill(db, user, acc, o, market_px, q["data_quality"])
    else:
        o.status = "PENDING"
    db.add(AuditLog(user_id=user.id, category="TRADING", action="order.paper", entity_type="order", entity_id=str(o.id),
                    after=order_out(o)))
    db.commit()
    return {"order": order_out(o), "risk": {"ok": True, "notes": rc.notes, "risk_amount": str(rc.risk_amount) if rc.risk_amount else None},
            "price_source": q["data_quality"]}


def _fill(db: Session, user: User, acc: TradingAccount, o: Order, px: Decimal, data_quality: str) -> Position:
    spec = spec_for(db, user, o.symbol or "", acc)
    comm = (spec.commission_per_lot_side or D(0)) * o.volume
    p = Position(account_id=acc.id, mode="PAPER", symbol=o.symbol or "", side=o.side, volume=o.volume, entry_price=px,
                 stop_loss=o.stop_loss, take_profit=o.take_profit, commission=comm, status="OPEN", strategy_id=o.strategy_id,
                 note=f"paper fill on {data_quality} quote")
    db.add(p)
    db.flush()
    o.status, o.executed_price, o.filled_at, o.position_id = "FILLED", px, utcnow(), p.id
    if comm:
        db.add(LedgerEntry(account_id=acc.id, entry_type="COMMISSION", amount=-comm, currency=acc.currency, data_source="PAPER",
                           verification="UNVERIFIED", reference=f"order {o.id}", position_id=p.id))
    notify(db, user, "POSITION", f"Paper {o.side} {dec_str(o.volume)} {o.symbol} @ {dec_str(px)}", f"price source: {data_quality}")
    return p


def close_position(db: Session, user: User, acc: TradingAccount, p: Position, reason: str = "MANUAL",
                   price: Decimal | None = None, commit: bool = True) -> dict[str, Any]:
    if p.status != "OPEN":
        raise TradingError("NOT_OPEN", "position is not open", 409)
    if price is None:
        q = quote(db, user, p.symbol)
        if q is None:
            raise TradingError("NO_QUOTE", "no quote for this symbol")
        price = D(q["bid"]) if p.side == "BUY" else D(q["ask"])
    spec = spec_for(db, user, p.symbol, acc)
    vpu = _vpu(spec)
    sign = 1 if p.side == "BUY" else -1
    gross = ((price - p.entry_price) * sign * p.volume * vpu).quantize(D("0.01"))
    comm = (spec.commission_per_lot_side or D(0)) * p.volume
    p.status, p.closed_at, p.close_price, p.close_reason = "CLOSED", utcnow(), price, reason
    p.commission += comm
    p.realized_pnl = gross - p.commission
    db.add(LedgerEntry(account_id=acc.id, entry_type="TRADE_PNL", amount=gross, currency=acc.currency, data_source="PAPER",
                       verification="UNVERIFIED", reference=f"position {p.id}", position_id=p.id))
    if comm:
        db.add(LedgerEntry(account_id=acc.id, entry_type="COMMISSION", amount=-comm, currency=acc.currency, data_source="PAPER",
                           verification="UNVERIFIED", reference=f"position {p.id}", position_id=p.id))
    db.add(AuditLog(user_id=user.id, category="TRADING", action="position.close", entity_type="position", entity_id=str(p.id),
                    after={"reason": reason, "price": str(price), "pnl": str(p.realized_pnl)}))
    sev = "warning" if reason in ("STOP_LOSS", "EMERGENCY_CLOSE") else "info"
    notify(db, user, "POSITION", f"Paper position closed ({reason}) {p.symbol}", f"P&L {p.realized_pnl}", severity=sev)
    if commit:
        db.commit()
    return position_out(db, user, p, acc)


def process_market(db: Session, user: User) -> dict[str, int]:
    """Evaluate pending orders and SL/TP of open paper positions against current quotes (called on each poll)."""
    filled = closed = 0
    accounts = {a.id: a for a in db.scalars(select(TradingAccount).where(TradingAccount.user_id == user.id,
                                                                          TradingAccount.account_type == "PAPER"))}
    if not accounts:
        return {"filled": 0, "closed": 0}
    for o in list(db.scalars(select(Order).where(Order.account_id.in_(accounts), Order.status == "PENDING"))):
        q = quote(db, user, o.symbol or "")
        if q is None or o.requested_price is None:
            continue
        ask, bid = D(q["ask"]), D(q["bid"])
        rp = o.requested_price
        buy = o.side == "BUY"
        if o.order_type == "LIMIT":
            hit = (buy and ask <= rp) or (not buy and bid >= rp)
        else:  # STOP
            hit = (buy and ask >= rp) or (not buy and bid <= rp)
        if hit and not emergency_state(db, user).get("stop_new_trades"):
            _fill(db, user, accounts[o.account_id], o, ask if o.side == "BUY" else bid, q["data_quality"])
            filled += 1
    for p in list(db.scalars(select(Position).where(Position.account_id.in_(accounts), Position.status == "OPEN"))):
        q = quote(db, user, p.symbol)
        if q is None:
            continue
        px = D(q["bid"]) if p.side == "BUY" else D(q["ask"])
        hit_sl = p.stop_loss is not None and ((p.side == "BUY" and px <= p.stop_loss) or (p.side == "SELL" and px >= p.stop_loss))
        hit_tp = p.take_profit is not None and ((p.side == "BUY" and px >= p.take_profit) or (p.side == "SELL" and px <= p.take_profit))
        if hit_sl or hit_tp:
            try:
                close_position(db, user, accounts[p.account_id], p, "STOP_LOSS" if hit_sl else "TAKE_PROFIT", px, commit=False)
                closed += 1
            except TradingError:
                continue
    db.commit()
    return {"filled": filled, "closed": closed}


# ---------------------------------------------------------------------------------------------- reconciliation
def reconcile(db: Session, user: User, acc: TradingAccount) -> dict[str, Any]:
    """Internal consistency for paper accounts; broker comparison for broker accounts (needs a connector)."""
    issues: list[str] = []
    positions = list(db.scalars(select(Position).where(Position.account_id == acc.id)))
    orders = list(db.scalars(select(Order).where(Order.account_id == acc.id)))
    filled_pos = {o.position_id for o in orders if o.status == "FILLED"}
    for p in positions:
        if p.id not in filled_pos:
            issues.append(f"position {p.id} has no filled order")
        if p.status == "CLOSED":
            has_pnl = db.scalar(select(func.count()).select_from(LedgerEntry).where(LedgerEntry.position_id == p.id,
                                                                                   LedgerEntry.entry_type == "TRADE_PNL"))
            if not has_pnl:
                issues.append(f"closed position {p.id} has no TRADE_PNL ledger entry")
    for o in orders:
        if o.status == "FILLED" and o.position_id is None:
            issues.append(f"filled order {o.id} has no position")
    external: dict[str, Any] | None = None
    if acc.account_type != "PAPER":
        b = broker_for(db, user)
        st = b.status()
        external = {"connector": st.as_json()}
        if st.status == "CONNECTED":
            theirs = b.positions()
            ours = [p for p in positions if p.status == "OPEN"]
            external["broker_open_positions"] = len(theirs)
            external["local_open_positions"] = len(ours)
            if len(theirs) != len(ours):
                issues.append("open position count differs from the broker")
    res = {"account_id": str(acc.id), "checked_at": utcnow().isoformat(), "balance": dec_str(balance(db, acc)),
           "positions": len(positions), "orders": len(orders), "consistent": not issues, "issues": issues, "external": external}
    db.add(AuditLog(user_id=user.id, category="TRADING", action="account.reconcile", entity_type="trading_account",
                    entity_id=str(acc.id), after={"consistent": not issues, "issues": issues[:20]}))
    db.commit()
    return res
