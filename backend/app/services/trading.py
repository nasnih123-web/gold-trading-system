"""Execution service: paper trading, idempotent orders, risk policy gate, emergency stop, reconciliation, live gate.

Safety model
* Only PAPER accounts are ever filled, by simulation against the current quote (MANUAL or labelled DEMO).
* LIVE is locked in this build: `live_status()` always reports locked, with every reason that applies. Even when the
  owner enables live trading in Settings, has confirmed risk limits and a broker connector is connected, the last
  reason remains LIVE_ADAPTER_NOT_INCLUDED - there is no code that sends an order to a broker.
* Every order needs an idempotency key. The same key with the same request returns the original order; the same key
  with a different request is rejected (409). Orders are never silently retried.
* Gates run in this order (Increment 1): account lock -> emergency stop -> idempotency -> drawdown halt -> mode
  (paper/live) -> instrument/spec/currency -> volume (min/max/step, never upsized) -> quote validity/freshness ->
  price levels -> equity snapshot -> margin/free margin -> risk policy (stop loss, max positions, per-trade risk,
  aggregate risk, loss limits, consecutive losses, leverage). Pending orders run the same checks again before a fill.
* P&L, risk and margin need a complete contract spec for the symbol (profile "account:<id>" then "default") and
  explicit FX rates for every currency hop. Nothing is guessed. See app/services/risk_engine.py.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models import AuditLog, Instrument, LedgerEntry, Order, Position, RiskConfiguration, TradingAccount, User
from app.modules.connectors.registry import broker_for
from app.modules.instruments.contract import Spec, dec_str
from app.services import demo_data
from app.services import risk_engine as R
from app.services.notify import notify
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
    return R.spec_for(db, user, symbol, account)


def balance(db: Session, account: TradingAccount) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.account_id == account.id)) or D(0)


def _engine_error(e: R.RiskEngineError) -> TradingError:
    return TradingError(e.code, e.message)


def _money(db: Session, user: User, spec: Spec, acc: TradingAccount) -> R.SpecMoney:
    try:
        return R.spec_money(db, user, spec, acc)
    except R.RiskEngineError as e:
        raise _engine_error(e) from e


def unrealized(db: Session, user: User, pos: Position, account: TradingAccount) -> Decimal | None:
    """Unrealized P&L in the account currency from a VALID quote and the position's own spec; None otherwise."""
    u, _qc, _prob = R.position_unrealized(db, user, pos, account, R.risk_config(db, user))
    return u.quantize(D("0.01")) if u is not None else None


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
    from app.services.live_gate import evaluate

    gate = evaluate(db, user)
    return {"locked": True, "live_requested": requested, "reasons": reasons, "paper_available": True,
            "gate": {"status": gate["status"], "allowed": gate["allowed"], "failed": gate["failed"]}}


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
    equity: Decimal | None = None
    margin_required: Decimal | None = None
    free_margin: Decimal | None = None
    aggregate_risk: Decimal | None = None
    trade_risk: dict[str, Any] | None = None

    def as_json(self) -> dict[str, Any]:
        def m(v: Decimal | None) -> str | None:
            return str(v.quantize(D("0.01"))) if v is not None else None

        return {"ok": self.ok, "violations": self.violations, "notes": self.notes, "risk_amount": m(self.risk_amount),
                "equity": m(self.equity), "margin_required": m(self.margin_required), "free_margin": m(self.free_margin),
                "aggregate_risk": m(self.aggregate_risk), "trade_risk": self.trade_risk}


def volume_violations(spec: Spec, volume: Decimal) -> list[str]:
    """Broker volume rules. A volume below the minimum is never raised to it; above the maximum is never cut."""
    out = []
    if volume <= 0:
        out.append("BAD_VOLUME: volume must be positive")
    if spec.min_volume and volume < spec.min_volume:
        out.append(f"BELOW_MIN_VOLUME: volume {dec_str(volume)} is below the minimum {dec_str(spec.min_volume)}; it is never upsized")
    if spec.max_volume and volume > spec.max_volume:
        out.append(f"ABOVE_MAX_VOLUME: volume {dec_str(volume)} is above the broker maximum {dec_str(spec.max_volume)}")
    if spec.volume_step and (volume / spec.volume_step) % 1 != 0:
        out.append(f"BAD_VOLUME_STEP: volume must be a multiple of {dec_str(spec.volume_step)}")
    return out


def risk_gate(db: Session, user: User, acc: TradingAccount, symbol: str, side: str, volume: Decimal, entry: Decimal,
              stop: Decimal | None, spec: Spec, cfg: RiskConfiguration | None = None,
              snap: R.EquitySnapshot | None = None) -> RiskCheck:
    """Every check an order (new or pending at fill time) must pass. Mandatory checks (equity, margin) always run;
    policy checks run when the owner saved limits. Unknown state = violation (fail closed)."""
    rc = RiskCheck(True)
    if cfg is None:
        cfg = R.risk_config(db, user)
    if snap is None:
        snap = R.equity_snapshot(db, user, acc, cfg)
    sm = _money(db, user, spec, acc)
    # --- equity (mandatory)
    eq = snap.equity if snap.valid else None
    rc.equity = eq
    if eq is None:
        rc.violations.append("EQUITY_UNVERIFIED: " + "; ".join(snap.problems))
    elif eq <= 0:
        rc.violations.append(f"NO_EQUITY: equity is {eq.quantize(D('0.01'))}")
    # --- margin (mandatory)
    mg = R.margin_for(db, user, spec, acc, symbol, volume, entry)
    rc.margin_required = mg.amount
    rc.free_margin = snap.free_margin
    if mg.status != "OK" or mg.amount is None:
        rc.violations.append(f"MARGIN_INCOMPLETE: margin cannot be computed (missing {', '.join(mg.missing)})")
    elif snap.free_margin is None:
        if eq is not None:
            rc.violations.append("MARGIN_UNVERIFIED: margin of an open position cannot be computed")
    elif mg.amount > snap.free_margin:
        rc.violations.append(f"INSUFFICIENT_MARGIN: required {mg.amount.quantize(D('0.01'))} > free margin "
                             f"{snap.free_margin.quantize(D('0.01'))} {acc.currency}")
    # --- per-trade risk (computed whenever there is a stop)
    if stop is not None:
        tr = R.trade_risk(sm, side, volume, entry, stop, cfg)
        rc.risk_amount, rc.trade_risk = tr.amount.quantize(D("0.01")), tr.as_json()
    if cfg is None:
        rc.notes.append("No risk limits saved: only the mandatory checks ran (paper only; live would be refused).")
        rc.ok = not rc.violations
        return rc
    needs_stop = bool(cfg.require_stop_loss or cfg.risk_per_trade is not None or cfg.aggregate_risk_limit is not None)
    if stop is None and needs_stop:
        rc.violations.append("NO_STOP_LOSS: the risk policy requires a stop loss on every order")
    open_pos = list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "OPEN")))
    if cfg.maximum_positions is not None and len(open_pos) >= cfg.maximum_positions:
        rc.violations.append(f"MAX_POSITIONS: {len(open_pos)} open, limit {cfg.maximum_positions}")
    if eq is not None and eq > 0:
        if rc.risk_amount is not None and cfg.risk_per_trade is not None:
            pct = rc.risk_amount / eq * 100
            if pct > cfg.risk_per_trade:
                rc.violations.append(f"RISK_PER_TRADE: {pct.quantize(D('0.01'))}% > limit {cfg.risk_per_trade}%")
        if cfg.aggregate_risk_limit is not None and rc.risk_amount is not None:
            agg: Decimal | None = rc.risk_amount
            for p in open_pos:
                if p.stop_loss is None:
                    rc.violations.append(f"AGGREGATE_RISK_UNBOUNDED: open position {p.symbol} {p.id} has no stop loss")
                    agg = None
                    break
                try:
                    psm = R.spec_money(db, user, R.spec_for(db, user, p.symbol, acc), acc)  # the position's own spec
                except R.RiskEngineError as e:
                    rc.violations.append(f"AGGREGATE_RISK_UNVERIFIED: {p.symbol}: {e.message}")
                    agg = None
                    break
                assert agg is not None
                agg += R.trade_risk(psm, p.side, p.volume, p.entry_price, p.stop_loss, cfg).amount
            if agg is not None:
                rc.aggregate_risk = agg.quantize(D("0.01"))
                if agg / eq * 100 > cfg.aggregate_risk_limit:
                    rc.violations.append(f"AGGREGATE_RISK: {(agg / eq * 100).quantize(D('0.01'))}% > limit {cfg.aggregate_risk_limit}%")
        now = utcnow()
        # Realized-loss limits: rolling 24 h / 7 d / 30 d windows of TRADE_PNL + COMMISSION + SWAP, measured against the
        # equity at the start of the window (current equity minus the window's realized P&L).
        for label, days, lim in (("DAILY_LOSS", 1, cfg.daily_loss_limit), ("WEEKLY_LOSS", 7, cfg.weekly_loss_limit),
                                 ("MONTHLY_LOSS", 30, cfg.monthly_loss_limit)):
            if lim is None:
                continue
            pnl = D(str(db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
                LedgerEntry.account_id == acc.id, LedgerEntry.entry_type.in_(("TRADE_PNL", "COMMISSION", "SWAP")),
                LedgerEntry.occurred_at >= now - timedelta(days=days))) or 0))
            if pnl < 0 and (eq - pnl) > 0 and (-pnl) / (eq - pnl) * 100 >= lim:
                rc.violations.append(f"{label}_LIMIT: loss {(-pnl).quantize(D('0.01'))} reached the {lim}% limit")
        if cfg.maximum_leverage is not None:
            total = mg.notional
            for p in open_pos:
                qc = R.current_quote(db, user, p.symbol, cfg)
                pm = (R.margin_for(db, user, R.spec_for(db, user, p.symbol, acc), acc, p.symbol, p.volume, (qc.bid + qc.ask) / 2)
                      if qc.valid and qc.bid is not None and qc.ask is not None else None)
                if pm is None or pm.notional is None or total is None:
                    total = None
                    break
                total += pm.notional
            if total is None:
                rc.violations.append("LEVERAGE_UNVERIFIED: notional of the order or an open position cannot be computed")
            elif total / eq > cfg.maximum_leverage:
                rc.violations.append(f"MAX_LEVERAGE: effective {(total / eq).quantize(D('0.01'))}x > limit {cfg.maximum_leverage}x")
    if cfg.consecutive_loss_limit:
        last = list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "CLOSED")
                               .order_by(Position.closed_at.desc()).limit(cfg.consecutive_loss_limit)))
        if len(last) == cfg.consecutive_loss_limit and all((p.realized_pnl or 0) < 0 for p in last):
            rc.violations.append(f"CONSECUTIVE_LOSSES: last {cfg.consecutive_loss_limit} trades lost")
    rc.ok = not rc.violations
    return rc


def _check_drawdown(db: Session, user: User, acc: TradingAccount, snap: R.EquitySnapshot, cfg: RiskConfiguration | None) -> None:
    st = R.update_drawdown(db, user, acc, snap, cfg)
    if st is not None and st.halted:
        db.commit()  # persist a fresh halt before refusing (the caller rolls back on TradingError)
        raise TradingError("DRAWDOWN_HALT", f"new trades are halted: {st.halt_reason}. The owner must resume "
                           "(Risk page / POST /trading/risk/resume).", 423, {"state": R.state_out(st, snap)})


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
    u = None
    sources = R.note_price_sources(p.note)
    if p.status == "OPEN":
        raw, qc, _prob = R.position_unrealized(db, user, p, acc, R.risk_config(db, user))
        u = raw.quantize(D("0.01")) if raw is not None else None
        if qc.valid and qc.data_quality:
            sources.add(qc.data_quality)
    prov = R.provenance_of(sources)
    return {"id": str(p.id), "account_id": str(p.account_id), "symbol": p.symbol, "side": p.side, "volume": dec_str(p.volume),
            "entry_price": dec_str(p.entry_price), "stop_loss": dec_str(p.stop_loss) if p.stop_loss is not None else None,
            "take_profit": dec_str(p.take_profit) if p.take_profit is not None else None, "status": p.status, "mode": p.mode,
            "opened_at": p.opened_at.isoformat(), "closed_at": p.closed_at.isoformat() if p.closed_at else None,
            "close_price": dec_str(p.close_price) if p.close_price is not None else None,
            "realized_pnl": dec_str(p.realized_pnl) if p.realized_pnl is not None else None,
            "commission": dec_str(p.commission), "close_reason": p.close_reason,
            "unrealized_pnl": str(u) if u is not None else None, "price_provenance": prov,
            "demo_derived": prov == "DEMO", "price_sources": sorted(sources)}


def _validate_levels(side: str, entry: Decimal, sl: Decimal | None, tp: Decimal | None) -> None:
    if sl is not None and ((side == "BUY" and sl >= entry) or (side == "SELL" and sl <= entry)):
        raise TradingError("BAD_STOP", "stop loss must be below entry for BUY and above for SELL")
    if tp is not None and ((side == "BUY" and tp <= entry) or (side == "SELL" and tp >= entry)):
        raise TradingError("BAD_TARGET", "take profit must be above entry for BUY and below for SELL")


def _quote_or_raise(db: Session, user: User, symbol: str, cfg: RiskConfiguration | None) -> R.QuoteCheck:
    qc = R.current_quote(db, user, symbol, cfg)
    if not qc.valid:
        code = {"MISSING": "NO_QUOTE", "STALE": "STALE_QUOTE"}.get(qc.status, "INVALID_QUOTE")
        raise TradingError(code, qc.reason or "no valid quote", 422, {"quote": qc.as_json()})
    return qc


def _replay_guard(acc: TradingAccount) -> None:
    """Increment 6: a replay account is driven only by the forward-test replay engine, and a replay quote context only
    ever prices its own sandboxed account. Neither can leak into the other."""
    rq = R.replay_context()
    if rq is not None and rq.account_id != acc.id:
        raise TradingError("REPLAY_CONTEXT_MISMATCH", "a replay quote can only be used for its own replay account", 409)
    if rq is None and acc.broker == R.REPLAY_BROKER:
        raise TradingError("REPLAY_ACCOUNT", "this paper account belongs to a forward-test replay; only the replay engine "
                           "trades it", 409)


def place_order(db: Session, user: User, req: OrderRequest,
                allowed_quote_qualities: tuple[str, ...] | None = None) -> dict[str, Any]:
    """`allowed_quote_qualities` (Increment 6) only tightens the gate: a forward test passes the provenance of the bars
    it decided on, so a fill can never silently happen on a DEMO / other-source quote."""
    acc = get_account(db, user, req.account_id)
    if req.strategy_id is not None:  # an order may only be tagged with the user's own strategy (review B1 audit)
        from app.services.ownership import NotOwned, owned_strategy

        try:
            owned_strategy(db, user, req.strategy_id)
        except NotOwned as exc:
            raise TradingError("NOT_FOUND", "strategy not found", 404) from exc
    _replay_guard(acc)
    R.lock_account(db, acc)  # serialises orders/fills of this account until commit (max positions, idempotency)
    # 1) emergency
    if emergency_state(db, user).get("stop_new_trades"):
        raise TradingError("EMERGENCY_STOP", "new trades are stopped (emergency). Resume first.", 423)
    # 2) idempotency (read after the lock: a concurrent request with the same key has committed or not started)
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == req.idempotency_key))
    if existing is not None:
        return _replay(existing, req, acc)
    # 3) mode
    if acc.account_type != "PAPER":
        st = live_status(db, user)
        raise TradingError("LIVE_LOCKED", "live order refused", 423, {"reasons": st["reasons"]})
    cfg = R.risk_config(db, user)
    # 4) drawdown halt (persisted; updated with the current VALID equity)
    snap = R.equity_snapshot(db, user, acc, cfg)
    _check_drawdown(db, user, acc, snap, cfg)
    # 5) instrument, spec, currency, volume
    inst = ensure_instrument(db, req.symbol)
    if req.volume <= 0:
        raise TradingError("BAD_VOLUME", "volume must be positive")
    spec = spec_for(db, user, req.symbol, acc)
    _money(db, user, spec, acc)  # refuses incomplete specs / missing FX
    vv = volume_violations(spec, req.volume)
    if vv:
        code, msg = vv[0].split(": ", 1)
        raise TradingError(code, msg, 422, {"violations": vv})
    # 6) quote validity / freshness
    qc = _quote_or_raise(db, user, req.symbol, cfg)
    assert qc.bid is not None and qc.ask is not None
    if allowed_quote_qualities is not None and qc.data_quality not in allowed_quote_qualities:
        raise TradingError("QUOTE_SOURCE_NOT_ALLOWED", f"quote source {qc.data_quality} is not one of "
                           f"{', '.join(allowed_quote_qualities)}", 422, {"quote": qc.as_json()})
    market_px = qc.ask if req.side == "BUY" else qc.bid
    ref = market_px if req.order_type == "MARKET" else req.price
    if ref is None:
        raise TradingError("PRICE_REQUIRED", "LIMIT and STOP orders need a price")
    _validate_levels(req.side, ref, req.stop_loss, req.take_profit)
    # 7) risk policy, equity and margin
    rc = risk_gate(db, user, acc, req.symbol, req.side, req.volume, ref, req.stop_loss, spec, cfg, snap)
    o = Order(user_id=user.id, account_id=acc.id, instrument_id=inst.id, side=req.side, order_type=req.order_type,
              volume=req.volume,
              requested_price=req.price, stop_loss=req.stop_loss, take_profit=req.take_profit, status="NEW",
              idempotency_key=req.idempotency_key, mode="PAPER", symbol=req.symbol, request_sha256=req.sha(),
              strategy_id=req.strategy_id)
    try:
        with db.begin_nested():  # the unique constraint is the final arbiter of the idempotency key
            db.add(o)
            db.flush()
    except IntegrityError:
        existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == req.idempotency_key))
        if existing is None:
            raise
        return _replay(existing, req, acc)
    dq = qc.data_quality or "UNKNOWN"
    if not rc.ok:
        o.status, o.reason = "REJECTED", "; ".join(rc.violations)
        db.add(AuditLog(user_id=user.id, category="TRADING", action="order.rejected", entity_type="order", entity_id=str(o.id),
                        after={"violations": rc.violations, "risk": rc.as_json()}))
        notify(db, user, "RISK", f"Order rejected by risk policy ({req.symbol})", o.reason, severity="warning")
        db.commit()
        return {"order": order_out(o), "risk": rc.as_json(), "price_source": dq, "quote": qc.as_json()}
    if req.order_type == "MARKET":
        _fill(db, user, acc, o, market_px, dq)
    else:
        o.status = "PENDING"
    db.add(AuditLog(user_id=user.id, category="TRADING", action="order.paper", entity_type="order", entity_id=str(o.id),
                    after=order_out(o) | {"risk": rc.as_json()}))
    db.commit()
    return {"order": order_out(o), "risk": rc.as_json(), "price_source": dq, "quote": qc.as_json()}


def _replay(existing: Order, req: OrderRequest, acc: TradingAccount) -> dict[str, Any]:
    if existing.request_sha256 == req.sha() and existing.account_id == acc.id:
        return {"order": order_out(existing), "idempotent_replay": True}
    raise TradingError("IDEMPOTENCY_CONFLICT", "this idempotency key was already used for a different order", 409)


def _fill(db: Session, user: User, acc: TradingAccount, o: Order, px: Decimal, data_quality: str) -> Position:
    sm = _money(db, user, spec_for(db, user, o.symbol or "", acc), acc)
    comm = sm.commission_side * o.volume
    now = R.clock_now()  # wall clock; replay clock for a forward-test replay account
    p = Position(account_id=acc.id, mode="PAPER", symbol=o.symbol or "", side=o.side, volume=o.volume, entry_price=px,
                 stop_loss=o.stop_loss, take_profit=o.take_profit, commission=comm, status="OPEN", strategy_id=o.strategy_id,
                 note=f"paper fill on {data_quality} quote", opened_at=now)
    db.add(p)
    db.flush()
    o.status, o.executed_price, o.filled_at, o.position_id = "FILLED", px, now, p.id
    if comm:
        db.add(LedgerEntry(account_id=acc.id, entry_type="COMMISSION", amount=-comm, currency=acc.currency, data_source="PAPER",
                           verification="UNVERIFIED", reference=f"order {o.id}", position_id=p.id))
    notify(db, user, "POSITION", f"Paper {o.side} {dec_str(o.volume)} {o.symbol} @ {dec_str(px)}", f"price source: {data_quality}")
    return p


def close_position(db: Session, user: User, acc: TradingAccount, p: Position, reason: str = "MANUAL",
                   price: Decimal | None = None, commit: bool = True, data_quality: str | None = None) -> dict[str, Any]:
    """`data_quality` labels where a caller-given price came from; it is recorded with the close (review N7)."""
    if p.status != "OPEN":
        raise TradingError("NOT_OPEN", "position is not open", 409)
    _replay_guard(acc)
    if price is None:
        qc = _quote_or_raise(db, user, p.symbol, R.risk_config(db, user))
        assert qc.bid is not None and qc.ask is not None
        price = qc.bid if p.side == "BUY" else qc.ask
        data_quality = qc.data_quality
    if data_quality:
        p.note = f"{p.note}; paper close on {data_quality} quote" if p.note else f"paper close on {data_quality} quote"
    sm = _money(db, user, spec_for(db, user, p.symbol, acc), acc)
    sign = 1 if p.side == "BUY" else -1
    gross = ((price - p.entry_price) * sign * p.volume * sm.vpu).quantize(D("0.01"))
    comm = sm.commission_side * p.volume
    p.status, p.closed_at, p.close_price, p.close_reason = "CLOSED", R.clock_now(), price, reason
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


def _claim(db: Session, o: Order, to_status: str) -> bool:
    """Atomic PENDING -> to_status transition; False when another worker already moved the order (no double fill)."""
    res = db.execute(update(Order).where(Order.id == o.id, Order.status == "PENDING").values(status=to_status)
                     .execution_options(synchronize_session=False))
    if res.rowcount != 1:  # type: ignore[attr-defined]
        db.expire(o)
        return False
    o.status = to_status
    return True


def _revalidate_pending(db: Session, user: User, acc: TradingAccount, o: Order, px: Decimal,
                        cfg: RiskConfiguration | None) -> tuple[list[str], RiskCheck | None]:
    """Mission 3.6: the full check set again at fill time, with the fill price as entry."""
    try:
        spec = spec_for(db, user, o.symbol or "", acc)
        _money(db, user, spec, acc)
        vv = volume_violations(spec, o.volume)
        if vv:
            return vv, None
        _validate_levels(o.side, px, o.stop_loss, o.take_profit)
    except TradingError as e:
        return [f"{e.code}: {e.message}"], None
    snap = R.equity_snapshot(db, user, acc, cfg)
    rc = risk_gate(db, user, acc, o.symbol or "", o.side, o.volume, px, o.stop_loss, spec, cfg, snap)
    return rc.violations, rc


def process_market(db: Session, user: User) -> dict[str, int]:
    """Evaluate SL/TP of open paper positions and pending orders against VALID current quotes, one account at a time
    under the account lock. Stale/invalid quotes trigger nothing. Pending orders are re-validated before a fill."""
    filled = closed = rejected = cancelled = 0
    # Replay accounts are driven bar by bar by the forward-test replay engine, never by live quotes.
    accounts = list(db.scalars(select(TradingAccount).where(TradingAccount.user_id == user.id, TradingAccount.account_type == "PAPER",
                                                            or_(TradingAccount.broker.is_(None),
                                                                TradingAccount.broker != R.REPLAY_BROKER))))
    for acc in accounts:
        R.lock_account(db, acc)
        cfg = R.risk_config(db, user)
        snap = R.equity_snapshot(db, user, acc, cfg)
        st = R.update_drawdown(db, user, acc, snap, cfg)
        for p in list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "OPEN"))):
            qc = R.current_quote(db, user, p.symbol, cfg)
            if not qc.valid:
                continue
            assert qc.bid is not None and qc.ask is not None
            px = qc.bid if p.side == "BUY" else qc.ask
            hit_sl = p.stop_loss is not None and ((p.side == "BUY" and px <= p.stop_loss) or (p.side == "SELL" and px >= p.stop_loss))
            hit_tp = p.take_profit is not None and ((p.side == "BUY" and px >= p.take_profit) or (p.side == "SELL" and px <= p.take_profit))
            if hit_sl or hit_tp:
                try:
                    close_position(db, user, acc, p, "STOP_LOSS" if hit_sl else "TAKE_PROFIT", px, commit=False,
                                   data_quality=qc.data_quality)
                    closed += 1
                except TradingError:
                    continue
        stopped = bool(emergency_state(db, user).get("stop_new_trades"))
        for o in list(db.scalars(select(Order).where(Order.account_id == acc.id, Order.status == "PENDING"))):
            if o.requested_price is None:
                continue
            qc = R.current_quote(db, user, o.symbol or "", cfg)
            if not qc.valid:
                continue
            assert qc.bid is not None and qc.ask is not None
            buy = o.side == "BUY"
            rp = o.requested_price
            if o.order_type == "LIMIT":
                hit = (buy and qc.ask <= rp) or (not buy and qc.bid >= rp)
            else:  # STOP
                hit = (buy and qc.ask >= rp) or (not buy and qc.bid <= rp)
            if not hit or stopped:  # emergency stop: the order stays PENDING and is not filled
                continue
            if st is not None and st.halted:
                if _claim(db, o, "CANCELLED"):
                    o.reason = f"DRAWDOWN_HALT: {st.halt_reason}"
                    db.add(AuditLog(user_id=user.id, category="TRADING", action="order.pending.cancelled", entity_type="order",
                                    entity_id=str(o.id), after={"reason": o.reason}))
                    cancelled += 1
                continue
            if not _claim(db, o, "FILLING"):
                continue
            px = qc.ask if buy else qc.bid
            violations, rc = _revalidate_pending(db, user, acc, o, px, cfg)
            if violations:
                o.status, o.reason = "REJECTED", "PENDING_REVALIDATION: " + "; ".join(violations)
                db.add(AuditLog(user_id=user.id, category="TRADING", action="order.pending.rejected", entity_type="order",
                                entity_id=str(o.id), after={"violations": violations, "fill_price": str(px),
                                                            "risk": rc.as_json() if rc else None}))
                notify(db, user, "RISK", f"Pending order rejected at activation ({o.symbol})", o.reason, severity="warning")
                rejected += 1
                continue
            _fill(db, user, acc, o, px, qc.data_quality or "UNKNOWN")
            db.add(AuditLog(user_id=user.id, category="TRADING", action="order.pending.filled", entity_type="order",
                            entity_id=str(o.id), after=order_out(o) | {"risk": rc.as_json() if rc else None}))
            filled += 1
        db.commit()
    return {"filled": filled, "closed": closed, "rejected": rejected, "cancelled": cancelled}


def cancel_order(db: Session, user: User, o: Order, reason: str = "cancelled by owner") -> bool:
    acc = db.get(TradingAccount, o.account_id)
    assert acc is not None
    R.lock_account(db, acc)
    if not _claim(db, o, "CANCELLED"):
        return False
    o.reason = reason
    db.add(AuditLog(user_id=user.id, category="TRADING", action="order.cancel", entity_type="order", entity_id=str(o.id)))
    db.commit()
    return True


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
            from app.modules.connectors.mt5 import MT5Error

            try:
                theirs = b.positions()
            except MT5Error as e:
                issues.append(f"broker read failed: {e.code}: {e.message}")
                theirs = None
        if st.status == "CONNECTED" and theirs is not None:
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
