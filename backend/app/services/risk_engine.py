"""Risk engine (Increment 1): one equity model, drawdown state, per-trade / aggregate risk, margin and order checks.

Every amount is a Decimal in the trading account's currency. Nothing is guessed:

* Quotes must be valid (bid > 0, ask >= bid) and fresh (age <= quote_max_age_seconds, default 300 s). A stale or
  invalid quote produces no fill, no unrealized P&L and therefore no equity (status != VALID).
* Equity = ledger balance (deposits, withdrawals, adjustments, realized P&L, commission, swap) + unrealized P&L of
  every open position, each priced with its OWN symbol's contract spec (profile ``account:<id>`` then ``default``)
  and converted into the account currency with explicit stored FX rates. If any open position cannot be priced the
  snapshot is not VALID and ``equity`` is None.
* Per-trade risk = (|entry - stop| + spread + slippage_buffer_ticks * tick_size) * volume * value_per_price_unit
  + round-trip commission + expected swap cost (expected_holding_nights * max(0, -swap_side) * volume). The same
  formula is used for every open position in aggregate risk, each with its own spec (never another symbol's).
* Margin = volume * contract_size * price * (margin_rate or 1/leverage), in the instrument's quote currency,
  converted into the account currency with an explicit FX rate. Missing data = MARGIN_INCOMPLETE (order refused).
* Drawdown: persisted high-water mark (only rises; cash-flow adjusted), day/week start equity (UTC day, ISO week in
  UTC). A breach halts new orders and pending fills until the owner resumes (audited). Restarts never reset it.

Currencies: tick_value and swap are in ``tick_value_currency`` (or the spec's ``account_currency`` when empty);
commission is in the spec's ``account_currency``; a spec without currencies is taken to be in the trading account's
currency (documented assumption of the v1 spec model).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import AccountRiskState, AuditLog, LedgerEntry, Position, RiskConfiguration, TradingAccount, User
from app.modules.instruments.contract import REQUIRED_FOR_SIZING, Spec, dec_str
from app.services import demo_data
from app.services.notify import notify
from app.services.quotes import quote

D = Decimal
DEFAULT_QUOTE_MAX_AGE_SECONDS = 300
CASH_FLOW_TYPES = ("DEPOSIT", "WITHDRAWAL", "ADJUSTMENT")
CENT = D("0.01")


class RiskEngineError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


# ---------------------------------------------------------------------------------------------- policy
def risk_config(db: Session, user: User) -> RiskConfiguration | None:
    return db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user.id, RiskConfiguration.account_id.is_(None)))


def quote_max_age(cfg: RiskConfiguration | None) -> int:
    return int(cfg.quote_max_age_seconds) if cfg is not None and cfg.quote_max_age_seconds else DEFAULT_QUOTE_MAX_AGE_SECONDS


def lock_account(db: Session, acc: TradingAccount) -> None:
    """Serialise risk-relevant writes per account: an UPDATE takes the row lock (PostgreSQL) / RESERVED lock (SQLite)
    and holds it until commit. Everything read after this sees the latest committed state."""
    db.execute(update(TradingAccount).where(TradingAccount.id == acc.id)
               .values(lock_version=TradingAccount.lock_version + 1, updated_at=TradingAccount.updated_at)
               .execution_options(synchronize_session=False))


# ---------------------------------------------------------------------------------------------- quotes
@dataclass
class QuoteCheck:
    status: str  # VALID | STALE | INVALID | MISSING
    bid: Decimal | None = None
    ask: Decimal | None = None
    as_of: datetime | None = None
    age_seconds: int | None = None
    data_quality: str | None = None
    reason: str | None = None

    @property
    def valid(self) -> bool:
        return self.status == "VALID"

    def as_json(self) -> dict[str, Any]:
        return {"status": self.status, "bid": dec_str(self.bid) if self.bid is not None else None,
                "ask": dec_str(self.ask) if self.ask is not None else None,
                "as_of": self.as_of.isoformat() if self.as_of else None, "age_seconds": self.age_seconds,
                "data_quality": self.data_quality, "reason": self.reason}


def check_quote(q: dict[str, Any] | None, max_age_seconds: int, now: datetime | None = None) -> QuoteCheck:
    if q is None:
        return QuoteCheck("MISSING", reason="no quote for this symbol")
    now = now or datetime.now(UTC)
    try:
        bid, ask = D(str(q["bid"])), D(str(q["ask"]))
        ts = datetime.fromisoformat(str(q["event_timestamp"]))
    except Exception:  # noqa: BLE001 - malformed quote = invalid, never guessed
        return QuoteCheck("INVALID", data_quality=q.get("data_quality"), reason="malformed quote")
    if ts.tzinfo is None:
        return QuoteCheck("INVALID", bid, ask, ts, None, q.get("data_quality"), "quote timestamp has no time zone")
    age = int((now - ts).total_seconds())
    base = dict(bid=bid, ask=ask, as_of=ts, age_seconds=age, data_quality=q.get("data_quality"))
    if bid <= 0 or ask <= 0 or ask < bid:
        return QuoteCheck("INVALID", reason=f"invalid quote (bid {bid}, ask {ask})", **base)  # type: ignore[arg-type]
    if age < -60:
        return QuoteCheck("INVALID", reason="quote timestamp is in the future", **base)  # type: ignore[arg-type]
    if age > max_age_seconds:
        return QuoteCheck("STALE", reason=f"quote is {age}s old (limit {max_age_seconds}s): enter a fresh quote",
                          **base)  # type: ignore[arg-type]
    return QuoteCheck("VALID", **base)  # type: ignore[arg-type]


# Increment 6 - forward-test REPLAY. While the replay engine executes one bar of a stored dataset it sets this context
# for exactly one sandboxed replay account and one symbol: the quote is the dataset bar's open +/- the run's spread,
# labelled data_quality "REPLAY", and its clock is the replay clock. Every other gate (spec, volume, margin, risk per
# trade, aggregate risk, drawdown, idempotency) runs unchanged. trading.place_order refuses an order when the context
# names a different account, and refuses any order on a replay account outside the context.
REPLAY_BROKER = "REPLAY"


@dataclass(frozen=True)
class ReplayQuote:
    account_id: Any
    symbol: str
    bid: Decimal
    ask: Decimal
    at: datetime


_replay: ContextVar[ReplayQuote | None] = ContextVar("gts_replay_quote", default=None)


def replay_context() -> ReplayQuote | None:
    return _replay.get()


def clock_now() -> datetime:
    """Wall clock, or the replay clock inside a replay context (drawdown day/week keys follow the replay)."""
    rq = _replay.get()
    return rq.at if rq is not None else datetime.now(UTC)


@contextmanager
def replay_quote(rq: ReplayQuote) -> Iterator[None]:
    token = _replay.set(rq)
    try:
        yield
    finally:
        _replay.reset(token)


def current_quote(db: Session, user: User, symbol: str, cfg: RiskConfiguration | None, now: datetime | None = None) -> QuoteCheck:
    rq = _replay.get()
    if rq is not None:
        if symbol != rq.symbol:
            return QuoteCheck("MISSING", reason=f"replay context has no quote for {symbol}")
        return check_quote({"bid": str(rq.bid), "ask": str(rq.ask), "event_timestamp": rq.at.isoformat(),
                            "data_quality": "REPLAY"}, quote_max_age(cfg), rq.at)
    return check_quote(quote(db, user, symbol), quote_max_age(cfg), now)


# ---------------------------------------------------------------------------------------------- specs / currency
def spec_for(db: Session, user: User, symbol: str, account: TradingAccount | None = None) -> Spec:
    """The contract spec of THIS symbol: profile ``account:<id>`` first, then ``default``. Never another symbol's."""
    from app.api.routes.instruments import to_spec
    from app.models import ContractSpec

    profiles = ([f"account:{account.id}"] if account is not None else []) + ["default"]
    for prof in profiles:
        row = db.scalar(select(ContractSpec).where(ContractSpec.user_id == user.id, ContractSpec.symbol == symbol,
                                                   ContractSpec.profile == prof))
        if row is not None:
            return to_spec(row, db)
    return Spec()


def fx(db: Session, user: User, from_ccy: str | None, to_ccy: str) -> tuple[Decimal, str | None]:
    """Explicit rate converting from_ccy into to_ccy (1 from = rate to). Same/unknown currency = 1."""
    from app.api.routes.instruments import fx_rate_for

    if not from_ccy or from_ccy == to_ccy:
        return D(1), None
    r = fx_rate_for(db, user.id, from_ccy, to_ccy)
    if r is None:
        raise RiskEngineError("CURRENCY_CONVERSION_REQUIRED",
                              f"no explicit FX rate {from_ccy}->{to_ccy} is saved: nothing is converted or assumed")
    return D(r.rate), r.source


def instrument_quote_currency(symbol: str) -> str | None:
    row = next((r for r in demo_data.INSTRUMENTS if r[0] == symbol), None)
    return row[5] if row else None


@dataclass
class SpecMoney:
    """A symbol's spec with every money factor already converted into the account currency."""

    spec: Spec
    vpu: Decimal  # account-currency value of a 1.0 price move on 1.0 volume
    commission_side: Decimal  # per 1.0 volume per side, account currency
    swap_long: Decimal | None
    swap_short: Decimal | None
    conversions: list[str] = field(default_factory=list)


def spec_money(db: Session, user: User, spec: Spec, acc: TradingAccount) -> SpecMoney:
    missing = spec.missing(REQUIRED_FOR_SIZING)
    if missing:
        raise RiskEngineError("INCOMPLETE_SPEC", f"contract spec incomplete ({', '.join(missing)}): risk and P&L cannot be computed")
    if spec.conversion_missing():
        raise RiskEngineError("CURRENCY_CONVERSION_REQUIRED",
                              "tick value and spec account currencies differ and no explicit FX rate is saved")
    conv: list[str] = []
    vpu = spec.value_per_price_unit()  # in spec.account_currency (tick currency converted with the explicit rate)
    spec_ccy = spec.account_currency or acc.currency
    rate, src = fx(db, user, spec_ccy, acc.currency)
    if spec_ccy != acc.currency:
        conv.append(f"{spec_ccy}->{acc.currency} @ {dec_str(rate)} ({src})")
    if spec.cross_currency and spec.fx_rate:
        conv.append(f"{spec.tick_value_currency}->{spec.account_currency} @ {dec_str(spec.fx_rate)} ({spec.fx_source})")
    swap_ccy = spec.tick_value_currency or spec_ccy
    swap_rate = D(1)
    if spec.swap_long is not None or spec.swap_short is not None:
        swap_rate, _ = fx(db, user, swap_ccy, acc.currency)
    return SpecMoney(
        spec, vpu * rate, (spec.commission_per_lot_side or D(0)) * rate,
        spec.swap_long * swap_rate if spec.swap_long is not None else None,
        spec.swap_short * swap_rate if spec.swap_short is not None else None, conv)


# ---------------------------------------------------------------------------------------------- per-trade risk
@dataclass
class TradeRisk:
    amount: Decimal
    price_distance: Decimal
    spread: Decimal
    slippage: Decimal
    commission: Decimal
    swap: Decimal
    conversions: list[str]

    def as_json(self) -> dict[str, Any]:
        return {"amount": dec_str(self.amount.quantize(CENT)), "price_distance": dec_str(self.price_distance),
                "spread": dec_str(self.spread), "slippage": dec_str(self.slippage),
                "commission": dec_str(self.commission.quantize(CENT)), "swap": dec_str(self.swap.quantize(CENT)),
                "conversions": self.conversions}


def trade_risk(sm: SpecMoney, side: str, volume: Decimal, entry: Decimal, stop: Decimal,
               cfg: RiskConfiguration | None) -> TradeRisk:
    spec = sm.spec
    dist = abs(entry - stop)
    spread = spec.spread or D(0)
    slip = (cfg.slippage_buffer_ticks or D(0)) * (spec.tick_size or D(0)) if cfg is not None else D(0)
    price_loss = (dist + spread + slip) * volume * sm.vpu
    comm = 2 * sm.commission_side * volume
    nights = (cfg.expected_holding_nights or 0) if cfg is not None else 0
    sw = sm.swap_long if side == "BUY" else sm.swap_short
    swap_cost = max(D(0), -(sw or D(0))) * volume * nights
    return TradeRisk(price_loss + comm + swap_cost, dist, spread, slip, comm, swap_cost, sm.conversions)


# ---------------------------------------------------------------------------------------------- margin
@dataclass
class Margin:
    status: str  # OK | INCOMPLETE
    amount: Decimal | None
    notional: Decimal | None
    missing: list[str] = field(default_factory=list)


def margin_for(db: Session, user: User, spec: Spec, acc: TradingAccount, symbol: str, volume: Decimal, price: Decimal) -> Margin:
    missing = []
    if not spec.contract_size:
        missing.append("contract_size")
    if not (spec.margin_rate or spec.leverage):
        missing.append("leverage|margin_rate")
    q_ccy = instrument_quote_currency(symbol)
    if q_ccy is None:
        missing.append("instrument quote currency")
    if missing:
        return Margin("INCOMPLETE", None, None, missing)
    assert spec.contract_size and q_ccy
    try:
        rate, _ = fx(db, user, q_ccy, acc.currency)
    except RiskEngineError:
        return Margin("INCOMPLETE", None, None, [f"fx_rate {q_ccy}->{acc.currency}"])
    notional = volume * spec.contract_size * price * rate
    amount = notional * spec.margin_rate if spec.margin_rate else notional / (spec.leverage or D(1))
    return Margin("OK", amount, notional)


# ---------------------------------------------------------------------------------------------- equity
@dataclass
class EquitySnapshot:
    account_id: str
    currency: str
    status: str  # VALID | UNVERIFIED
    balance: Decimal
    cash_flows: Decimal
    realized_pnl: Decimal
    commission: Decimal
    swap: Decimal
    unrealized_pnl: Decimal | None
    equity: Decimal | None
    used_margin: Decimal | None
    free_margin: Decimal | None
    margin_status: str  # OK | INCOMPLETE
    as_of: datetime
    open_positions: int
    problems: list[str] = field(default_factory=list)
    positions: list[dict[str, Any]] = field(default_factory=list)
    # Review N7: where the prices behind balance / equity / P&L came from (fills, closes and the current quotes of open
    # positions). Any DEMO (synthetic) price makes the whole figure DEMO provenance - never a market result.
    price_sources: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.status == "VALID"

    @property
    def demo_derived(self) -> bool:
        return "DEMO" in self.price_sources

    @property
    def provenance(self) -> str | None:
        return provenance_of(self.price_sources)

    def as_json(self) -> dict[str, Any]:
        def m(v: Decimal | None) -> str | None:
            return dec_str(v.quantize(CENT)) if v is not None else None

        return {"account_id": self.account_id, "currency": self.currency, "status": self.status, "balance": m(self.balance),
                "cash_flows": m(self.cash_flows), "realized_pnl": m(self.realized_pnl), "commission": m(self.commission),
                "swap": m(self.swap), "unrealized_pnl": m(self.unrealized_pnl), "equity": m(self.equity),
                "used_margin": m(self.used_margin), "free_margin": m(self.free_margin), "margin_status": self.margin_status,
                "as_of": self.as_of.isoformat(), "open_positions": self.open_positions, "problems": self.problems,
                "positions": self.positions, "provenance": self.provenance, "demo_derived": self.demo_derived,
                "price_sources": self.price_sources, "provenance_warning": DEMO_WARNING if self.demo_derived else None}


DEMO_WARNING = "DEMO provenance: derived from synthetic DEMO quotes - not a market result"
_PRICE_SOURCE = re.compile(r"paper (?:fill|close) on ([A-Za-z_]+) quote")


def provenance_of(sources: list[str] | set[str]) -> str | None:
    """DEMO if any source is DEMO; the single source when there is one; MIXED for several; None when no price used."""
    s = set(sources)
    if not s:
        return None
    if "DEMO" in s:
        return "DEMO"
    return next(iter(s)) if len(s) == 1 else "MIXED"


def note_price_sources(note: str | None) -> set[str]:
    return set(_PRICE_SOURCE.findall(note or ""))


def account_price_sources(db: Session, acc: TradingAccount) -> set[str]:
    """Price sources recorded at fill / close time for every position of the account (open and closed)."""
    out: set[str] = set()
    for n in db.scalars(select(Position.note).where(Position.account_id == acc.id, Position.note.is_not(None))):
        out |= note_price_sources(n)
    return out


def _sum(db: Session, acc: TradingAccount, types: tuple[str, ...] | None = None) -> Decimal:
    q = select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.account_id == acc.id)
    if types is not None:
        q = q.where(LedgerEntry.entry_type.in_(types))
    return D(str(db.scalar(q) or 0))


def position_unrealized(db: Session, user: User, p: Position, acc: TradingAccount, cfg: RiskConfiguration | None,
                        now: datetime | None = None) -> tuple[Decimal | None, QuoteCheck, str | None]:
    qc = current_quote(db, user, p.symbol, cfg, now)
    if not qc.valid:
        return None, qc, f"{p.symbol}: {qc.reason}"
    try:
        sm = spec_money(db, user, spec_for(db, user, p.symbol, acc), acc)
    except RiskEngineError as e:
        return None, qc, f"{p.symbol}: {e.message}"
    assert qc.bid is not None and qc.ask is not None
    px = qc.bid if p.side == "BUY" else qc.ask
    sign = 1 if p.side == "BUY" else -1
    return (px - p.entry_price) * sign * p.volume * sm.vpu, qc, None


def equity_snapshot(db: Session, user: User, acc: TradingAccount, cfg: RiskConfiguration | None = None,
                    now: datetime | None = None) -> EquitySnapshot:
    now = now or clock_now()
    bal = _sum(db, acc)
    problems: list[str] = []
    upnl = D(0)
    used = D(0)
    margin_ok = True
    rows: list[dict[str, Any]] = []
    oldest = now
    sources = account_price_sources(db, acc)
    positions = list(db.scalars(select(Position).where(Position.account_id == acc.id, Position.status == "OPEN")))
    for p in positions:
        u, qc, prob = position_unrealized(db, user, p, acc, cfg, now)
        if qc.valid and qc.data_quality:
            sources.add(qc.data_quality)
        if prob:
            problems.append(prob)
        else:
            assert u is not None
            upnl += u
        if qc.as_of is not None and qc.as_of < oldest:
            oldest = qc.as_of
        mg = None
        if qc.valid:
            assert qc.bid is not None and qc.ask is not None
            mg = margin_for(db, user, spec_for(db, user, p.symbol, acc), acc, p.symbol, p.volume, (qc.bid + qc.ask) / 2)
            if mg.status == "OK" and mg.amount is not None:
                used += mg.amount
            else:
                margin_ok = False
        else:
            margin_ok = False
        rows.append({"id": str(p.id), "symbol": p.symbol, "unrealized_pnl": dec_str(u.quantize(CENT)) if u is not None else None,
                     "quote": qc.status, "margin": dec_str(mg.amount.quantize(CENT)) if mg and mg.amount is not None else None,
                     "quote_source": qc.data_quality})
    valid = not problems
    eq = bal + upnl if valid else None
    return EquitySnapshot(
        str(acc.id), acc.currency, "VALID" if valid else "UNVERIFIED", bal, _sum(db, acc, CASH_FLOW_TYPES),
        _sum(db, acc, ("TRADE_PNL",)), _sum(db, acc, ("COMMISSION",)), _sum(db, acc, ("SWAP",)),
        upnl if valid else None, eq, used if margin_ok else None,
        (eq - used) if (eq is not None and margin_ok) else None, "OK" if margin_ok else "INCOMPLETE", oldest, len(positions),
        problems, rows, sorted(sources))


# ---------------------------------------------------------------------------------------------- drawdown state
def _keys(now: datetime) -> tuple[str, str]:
    iso = now.astimezone(UTC).isocalendar()
    return now.astimezone(UTC).date().isoformat(), f"{iso.year}-W{iso.week:02d}"


def _pct(peak: Decimal, eq: Decimal) -> Decimal:
    return ((peak - eq) / peak * 100) if peak > 0 else D(0)


def get_state(db: Session, acc: TradingAccount) -> AccountRiskState | None:
    return db.get(AccountRiskState, acc.id)


def drawdowns(st: AccountRiskState, eq: Decimal) -> dict[str, Decimal]:
    return {"OVERALL": _pct(st.high_water_mark, eq), "DAILY": _pct(st.day_start_equity, eq), "WEEKLY": _pct(st.week_start_equity, eq)}


def breaches(st: AccountRiskState, eq: Decimal, cfg: RiskConfiguration | None) -> list[tuple[str, Decimal, Decimal]]:
    if cfg is None:
        return []
    dd = drawdowns(st, eq)
    out = []
    for policy, lim in (("OVERALL", cfg.maximum_drawdown), ("DAILY", cfg.daily_drawdown_limit), ("WEEKLY", cfg.weekly_drawdown_limit)):
        if lim is not None and dd[policy] >= lim:
            out.append((policy, dd[policy], D(lim)))
    return out


def update_drawdown(db: Session, user: User, acc: TradingAccount, snap: EquitySnapshot, cfg: RiskConfiguration | None,
                    now: datetime | None = None) -> AccountRiskState | None:
    """Advance the persisted state with a VALID equity reading; halt on a breach. Returns the state (None if no VALID
    equity was ever observed). An UNVERIFIED snapshot changes nothing (no equity is fabricated)."""
    now = now or clock_now()
    st = get_state(db, acc)
    if not snap.valid or snap.equity is None:
        return st
    eq = snap.equity
    day, week = _keys(now)
    if st is None:
        st = AccountRiskState(account_id=acc.id, currency=acc.currency, high_water_mark=eq, hwm_at=now, day_key=day,
                              day_start_equity=eq, week_key=week, week_start_equity=eq, last_equity=eq, last_equity_at=now,
                              halted=False)
        db.add(st)
    if st.day_key != day:
        st.day_key, st.day_start_equity = day, eq
    if st.week_key != week:
        st.week_key, st.week_start_equity = week, eq
    if eq > st.high_water_mark:
        st.high_water_mark, st.hwm_at = eq, now
    st.last_equity, st.last_equity_at = eq, now
    db.flush()
    if not st.halted:
        hits = breaches(st, eq, cfg)
        if hits:
            policy, pct, lim = hits[0]
            st.halted, st.halt_policy, st.halted_at = True, policy, now
            st.halt_drawdown_pct, st.halt_equity = pct.quantize(CENT), eq
            st.halt_reason = "; ".join(f"{p} drawdown {v.quantize(CENT)}% >= limit {dec_str(limit)}%" for p, v, limit in hits)
            st.resumed_at, st.resume_note = None, None
            db.add(AuditLog(user_id=user.id, category="TRADING", action="risk.drawdown.halt", entity_type="trading_account",
                            entity_id=str(acc.id), after=state_out(st, snap)))
            notify(db, user, "RISK", f"Trading halted: {policy} drawdown ({acc.alias})", st.halt_reason, severity="critical")
            db.flush()
    return st


def apply_cash_flow(db: Session, acc: TradingAccount, amount: Decimal) -> None:
    """A deposit / withdrawal / adjustment moves the reference levels by the same amount, so a withdrawal is not a
    drawdown and a deposit is not a new peak. Levels never go below zero."""
    st = get_state(db, acc)
    if st is None:
        return
    st.high_water_mark = max(D(0), st.high_water_mark + amount)
    st.day_start_equity = max(D(0), st.day_start_equity + amount)
    st.week_start_equity = max(D(0), st.week_start_equity + amount)
    st.last_equity = st.last_equity + amount


def state_out(st: AccountRiskState | None, snap: EquitySnapshot | None = None) -> dict[str, Any]:
    if st is None:
        return {"initialized": False, "halted": False}
    eq = snap.equity if snap is not None and snap.valid else None
    dd = drawdowns(st, eq) if eq is not None else None
    return {
        "initialized": True, "currency": st.currency, "high_water_mark": dec_str(st.high_water_mark.quantize(CENT)),
        "hwm_at": st.hwm_at.isoformat(), "day_key": st.day_key, "day_start_equity": dec_str(st.day_start_equity.quantize(CENT)),
        "week_key": st.week_key, "week_start_equity": dec_str(st.week_start_equity.quantize(CENT)),
        "last_equity": dec_str(st.last_equity.quantize(CENT)), "last_equity_at": st.last_equity_at.isoformat(),
        "drawdown_pct": {k: dec_str(v.quantize(CENT)) for k, v in dd.items()} if dd else None,
        "halted": st.halted, "halt_policy": st.halt_policy, "halt_reason": st.halt_reason,
        "halt_drawdown_pct": dec_str(st.halt_drawdown_pct) if st.halt_drawdown_pct is not None else None,
        "halt_equity": dec_str(st.halt_equity.quantize(CENT)) if st.halt_equity is not None else None,
        "halted_at": st.halted_at.isoformat() if st.halted_at else None,
        "resumed_at": st.resumed_at.isoformat() if st.resumed_at else None, "resume_note": st.resume_note,
    }


RESUME_PHRASE = "RESUME TRADING"


def resume(db: Session, user: User, acc: TradingAccount, reset_high_water_mark: bool, note: str | None,
           now: datetime | None = None) -> dict[str, Any]:
    """Owner re-approval after a drawdown halt. Refused while a breach is still active, except an OVERALL breach the
    owner explicitly accepts by resetting the high-water mark to the current equity (audited before/after)."""
    now = now or datetime.now(UTC)
    lock_account(db, acc)
    cfg = risk_config(db, user)
    snap = equity_snapshot(db, user, acc, cfg, now)
    if not snap.valid or snap.equity is None:
        raise RiskEngineError("EQUITY_UNVERIFIED", "equity cannot be verified now: " + "; ".join(snap.problems))
    st = update_drawdown(db, user, acc, snap, cfg, now)
    if st is None or not st.halted:
        raise RiskEngineError("NOT_HALTED", "this account is not halted")
    before = state_out(st, snap)
    active = breaches(st, snap.equity, cfg)
    if any(p == "OVERALL" for p, _, _ in active) and reset_high_water_mark:
        st.high_water_mark, st.hwm_at = snap.equity, now
        active = breaches(st, snap.equity, cfg)
    if active:
        raise RiskEngineError("BREACH_STILL_ACTIVE", "; ".join(
            f"{p} drawdown {v.quantize(CENT)}% >= limit {dec_str(limit)}%" for p, v, limit in active)
            + (" (daily/weekly: wait for the next period; overall: resume with reset_high_water_mark)"))
    st.halted, st.resumed_at, st.resume_note = False, now, (note or "")[:500] or None
    after = state_out(st, snap)
    db.add(AuditLog(user_id=user.id, category="TRADING", action="risk.drawdown.resume", entity_type="trading_account",
                    entity_id=str(acc.id), before=before, after=after | {"reset_high_water_mark": reset_high_water_mark}))
    notify(db, user, "RISK", f"Trading resumed by the owner ({acc.alias})", note or "", severity="warning")
    db.commit()
    return after

