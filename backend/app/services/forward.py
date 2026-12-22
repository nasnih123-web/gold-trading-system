"""Forward testing (Increment 6, mission section 8).

A forward run evaluates ONE immutable strategy version on ONE symbol / timeframe / data source, bar by bar, using only
bars that are CLOSED at decision time, and records every decision when it is made. Entries become real paper orders
through the normal execution path (`trading.place_order`: emergency stop, idempotency, drawdown halt, spec, volume,
quote validity, margin, risk per trade, aggregate risk ...). Nothing here sends anything to a broker.

Modes
* LIVE   - bars are aggregated from the ticks one market-data provider delivered (ProviderTick). A bar is evaluated
           only after it closed, only if every tick in it carries the same allowed provenance (never DEMO /
           UNDECLARED), and only while it is fresh: a bar whose close is more than `max_decision_delay_bars` bars old
           when the run sees it is recorded SKIPPED_LATE and traded never (no back-filling after downtime). The entry
           fills at the current quote, which must be VALID (fresh) and of the same provenance as the bars. SL / TP are
           managed by the paper engine (process_market) on live quotes; strategy exits close at the live quote.
* REPLAY - walks a stored dataset bar by bar. Clearly labelled REPLAY (not live) in every record. A decision on the
           close of bar i executes at the open of bar i+1 (open +/- half the configured spread, plus configured
           slippage against the trader), inside a replay quote context bound to a dedicated sandboxed paper account
           (risk_engine.replay_quote), so the same risk gate runs. SL / TP are checked on later bars' high / low with
           the backtest engine's rules (stop first when both are touched; gaps fill at the open).

Restart safety
* `cursor_bar_time` (last processed bar) and `state` (pending action, bars in position) are committed with each
  decision; a restart resumes after the cursor, so no bar is evaluated twice.
* forward_decisions has UNIQUE(run_id, bar_time) and UNIQUE(run_id, seq); forward_trades has UNIQUE(entry_decision_id);
  the paper order's idempotency key is derived from the decision (fwd:<run>:<seq>), so a crash between placing the
  order and recording the trade replays the SAME order instead of creating a second one.
* One step per run at a time in this process (non-blocking lock); across processes the row lock + constraints decide.

Traceability: every run stores the strategy version, definition hash, engine version, data source + class, config and
its hash; every decision stores its data timestamp (bar close), decision time, execution time and a record hash that
chains to the previous decision (genesis = config hash). The report has a result hash over the trades and metrics.
"""

from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from math import isnan
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    BacktestRun,
    ForwardDecision,
    ForwardRun,
    ForwardTrade,
    LedgerEntry,
    MarketCandle,
    MarketDataset,
    Order,
    Position,
    ProviderTick,
    Strategy,
    StrategyVersion,
    TradingAccount,
    User,
)
from app.modules.backtesting.engine import Candle
from app.modules.forward import metrics as FM
from app.modules.market_data.store import TF_MINUTES, canonical_sha256
from app.modules.market_data.timeseries import aggregate
from app.modules.strategies.rules import StrategyDefinition, atr, compute_series, eval_group
from app.services import risk_engine as R
from app.services import trading as T

D = Decimal
log = logging.getLogger("gts.forward")
FORWARD_ENGINE_VERSION = "forward-engine/1.0.0"
DISALLOWED_PROVENANCE = ("DEMO", "UNDECLARED")
MAX_LIVE_HISTORY_BARS = 2000


class ForwardError(Exception):
    def __init__(self, code: str, message: str, http: int = 422) -> None:
        super().__init__(message)
        self.code, self.message, self.http = code, message, http


def tf_delta(timeframe: str) -> timedelta:
    return timedelta(weeks=1) if timeframe == "W1" else timedelta(minutes=TF_MINUTES[timeframe])


def _iso(t: datetime | None) -> str | None:
    return t.astimezone(UTC).isoformat() if t is not None else None


def _aware(t: datetime | None) -> datetime | None:
    if t is None:
        return None
    return t if t.tzinfo is not None else t.replace(tzinfo=UTC)


# ---------------------------------------------------------------------------------------------- creation
def create_run(db: Session, user: User, body: dict[str, Any]) -> ForwardRun:
    version = db.get(StrategyVersion, UUID(str(body["strategy_version_id"])))
    strat = db.get(Strategy, version.strategy_id) if version else None
    if version is None or strat is None or strat.user_id != user.id:
        raise ForwardError("UNKNOWN_STRATEGY_VERSION", "strategy version not found", 404)
    try:
        StrategyDefinition.model_validate(version.definition)
    except Exception as exc:  # noqa: BLE001
        raise ForwardError("INVALID_STRATEGY", f"strategy version does not validate: {exc}") from exc
    symbol, timeframe, mode = body["symbol"], body["timeframe"], body["mode"]
    if timeframe not in TF_MINUTES:
        raise ForwardError("BAD_TIMEFRAME", f"unknown timeframe {timeframe}")
    try:
        T.ensure_instrument(db, symbol)
    except T.TradingError as e:
        raise ForwardError(e.code, e.message, e.http) from e
    volume = D(str(body["volume"]))
    if volume <= 0:
        raise ForwardError("BAD_VOLUME", "volume must be positive")
    cfg: dict[str, Any] = {"volume": str(volume)}
    provider_id = dataset_id = None
    if mode == "LIVE":
        provider_id = body.get("provider_id")
        if not provider_id:
            raise ForwardError("PROVIDER_REQUIRED", "a LIVE forward test needs the market-data provider whose ticks build the bars")
        acc = T.get_account(db, user, UUID(str(body["account_id"]))) if body.get("account_id") else None
        if acc is None or acc.account_type != "PAPER" or acc.broker == R.REPLAY_BROKER or acc.archived:
            raise ForwardError("PAPER_ACCOUNT_REQUIRED", "choose an active PAPER account (not a replay account)")
        last = db.scalars(select(ProviderTick).where(ProviderTick.user_id == user.id, ProviderTick.symbol == symbol,
                                                     ProviderTick.provider_id == provider_id)
                          .order_by(ProviderTick.received_timestamp.desc()).limit(1)).first()
        if last is None:
            raise ForwardError("NO_PROVIDER_DATA", f"no ticks from provider {provider_id} for {symbol} yet: connect and poll "
                               "the provider first", 409)
        if last.provenance in DISALLOWED_PROVENANCE:
            raise ForwardError("PROVENANCE_NOT_ALLOWED", f"provider data is labelled {last.provenance}: a forward test needs "
                               "provenance-labelled market data")
        data_class, data_source = last.provenance, f"provider {provider_id} ticks -> {timeframe} bars"
        cfg["max_decision_delay_bars"] = int(body.get("max_decision_delay_bars") or 1)
        initial = T.balance(db, acc)
    elif mode == "REPLAY":
        ds = db.get(MarketDataset, UUID(str(body["dataset_id"]))) if body.get("dataset_id") else None
        if ds is None or ds.user_id != user.id:
            raise ForwardError("UNKNOWN_DATASET", "dataset not found", 404)
        if ds.symbol != symbol or ds.timeframe != timeframe:
            raise ForwardError("DATASET_MISMATCH", f"dataset is {ds.symbol} {ds.timeframe}, not {symbol} {timeframe}")
        dataset_id = ds.id
        data_class, data_source = ds.data_class, f"REPLAY of dataset {ds.id} ({ds.source_label}; sha256 {ds.data_sha256[:12]})"
        spread, slip = D(str(body.get("spread", "0"))), D(str(body.get("slippage", "0")))
        initial = D(str(body.get("initial_balance") or "10000"))
        if spread < 0 or slip < 0 or initial <= 0:
            raise ForwardError("BAD_COSTS", "spread and slippage must be >= 0 and the starting balance > 0")
        cfg |= {"spread": str(spread), "slippage": str(slip), "initial_balance": str(initial),
                "currency": body.get("currency") or "USD", "dataset_sha256": ds.data_sha256}
        acc = TradingAccount(user_id=user.id, alias=f"Forward replay: {body.get('name') or symbol}"[:80], account_type="PAPER",
                             broker=R.REPLAY_BROKER, currency=cfg["currency"])
        db.add(acc)
        db.flush()
        db.add(LedgerEntry(account_id=acc.id, entry_type="DEPOSIT", amount=initial, currency=acc.currency, data_source="PAPER",
                           verification="UNVERIFIED", reference="forward replay starting balance",
                           note="paper money - replay, not real"))
    else:
        raise ForwardError("BAD_MODE", "mode must be LIVE or REPLAY")
    defn_sha = canonical_sha256(version.definition)
    ident = {"mode": mode, "strategy_version_id": str(version.id), "strategy_definition_sha256": defn_sha, "symbol": symbol,
             "timeframe": timeframe, "provider_id": provider_id, "dataset_id": str(dataset_id) if dataset_id else None,
             "data_class": data_class, "engine_version": FORWARD_ENGINE_VERSION, "config": cfg}
    cfg_sha = canonical_sha256(ident)
    run = ForwardRun(user_id=user.id, name=(body.get("name") or f"{symbol} {timeframe} {mode}")[:120], mode=mode,
                     strategy_id=strat.id, strategy_version_id=version.id, strategy_version=version.version,
                     strategy_definition_sha256=defn_sha, symbol=symbol, timeframe=timeframe, provider_id=provider_id,
                     dataset_id=dataset_id, data_source=data_source[:200], data_class=data_class, account_id=acc.id,
                     config=cfg, config_sha256=cfg_sha, engine_version=FORWARD_ENGINE_VERSION, initial_equity=initial,
                     state={}, seq=0, chain_sha256=cfg_sha, status="CREATED")
    db.add(run)
    db.flush()
    from app.models import AuditLog

    db.add(AuditLog(user_id=user.id, category="TRADING", action="forward.create", entity_type="forward_run", entity_id=str(run.id),
                    after=ident))
    db.commit()
    return run


def get_run(db: Session, user: User, run_id: UUID) -> ForwardRun:
    run = db.get(ForwardRun, run_id)
    if run is None or run.user_id != user.id:
        raise ForwardError("NOT_FOUND", "forward run not found", 404)
    return run


def set_status(db: Session, user: User, run: ForwardRun, action: str) -> ForwardRun:
    now = datetime.now(UTC)
    if action == "start":
        if run.status == "COMPLETED":
            raise ForwardError("COMPLETED", "this replay has finished", 409)
        if run.started_at is None:
            run.started_at = now
            # LIVE: bars that closed before the run started are warm-up history only, never decisions.
            run.state = dict(run.state or {}) | {"decide_after": now.isoformat()}
        run.status, run.stopped_at = "RUNNING", None
    elif action == "stop":
        if run.status == "RUNNING":
            run.status, run.stopped_at = "STOPPED", now
    else:
        raise ForwardError("BAD_ACTION", f"unknown action {action}", 404)
    db.commit()
    return run


# ---------------------------------------------------------------------------------------------- strategy evaluation
def _defn(run: ForwardRun, db: Session) -> StrategyDefinition:
    v = db.get(StrategyVersion, run.strategy_version_id)
    assert v is not None
    if canonical_sha256(v.definition) != run.strategy_definition_sha256:
        raise ForwardError("STRATEGY_CHANGED", "the strategy version's definition no longer matches the hash recorded at "
                           "creation: the run is stopped", 409)
    return StrategyDefinition.model_validate(v.definition)


def decide(defn: StrategyDefinition, candles: list[Candle], in_position: str | None, bars_held: int) -> dict[str, Any]:
    """Decision on the LAST bar of `candles` (all closed). Returns action, reasons, stop / target distances."""
    if len(candles) < 2:
        return {"action": "WARMUP", "reasons": ["not enough closed bars yet"]}
    o, h, lo, c = ([getattr(k, f) for k in candles] for f in ("o", "h", "l", "c"))
    s = compute_series(defn, o, h, lo, c)
    i = len(candles) - 1
    if in_position:
        grp = defn.exit_long if in_position == "BUY" else defn.exit_short
        if grp is not None and eval_group(s, grp, i):
            return {"action": "EXIT", "reasons": ["strategy exit condition"]}
        opposite = defn.entry_short if in_position == "BUY" else defn.entry_long
        if opposite is not None and eval_group(s, opposite, i):  # same rule as the backtest engine
            return {"action": "EXIT", "reasons": ["opposite entry signal"]}
        if defn.exit_after_bars and bars_held >= defn.exit_after_bars:
            return {"action": "EXIT", "reasons": [f"time exit after {defn.exit_after_bars} bars"]}
        return {"action": "HOLD", "reasons": []}
    side = "BUY" if eval_group(s, defn.entry_long, i) else ("SELL" if eval_group(s, defn.entry_short, i) else None)
    if side is None:
        return {"action": "NONE", "reasons": []}
    ref = D(str(c[i]))
    sl = defn.stop_loss
    if sl.type == "atr":
        a = atr(h, lo, c, sl.period)[i]
        if isnan(a):
            return {"action": "WARMUP", "reasons": ["ATR not available yet (warm-up)"]}
        dist = D(str(round(sl.value * a, 5)))
        stop_kind = "points"
    elif sl.type == "percent":
        dist, stop_kind = D(str(sl.value)), "percent"
    else:
        dist, stop_kind = D(str(sl.value)), "points"
    out = {"action": "ENTER_LONG" if side == "BUY" else "ENTER_SHORT", "side": side, "reference": ref,
           "stop": {"kind": stop_kind, "value": str(dist)},
           "target": ({"kind": defn.take_profit.type, "value": str(defn.take_profit.value)} if defn.take_profit else None),
           "reasons": [f"{cnd.left} {cnd.op} {cnd.right}" for g in ((defn.entry_long if side == "BUY" else defn.entry_short),)
                       if g for cnd in [*g.all, *g.any]]}
    return out


def levels(side: str, entry: Decimal, stop: dict[str, str], target: dict[str, str] | None) -> tuple[Decimal, Decimal | None]:
    """Stop / target relative to the actual fill (same convention as the backtest engine)."""
    buy = side == "BUY"
    dist = entry * D(stop["value"]) / 100 if stop["kind"] == "percent" else D(stop["value"])
    sl = entry - dist if buy else entry + dist
    tp = None
    if target:
        v = D(target["value"])
        td = dist * v if target["kind"] == "r_multiple" else (entry * v / 100 if target["kind"] == "percent" else v)
        tp = entry + td if buy else entry - td
    q = D("0.00001")
    return sl.quantize(q), (tp.quantize(q) if tp is not None else None)


# ---------------------------------------------------------------------------------------------- records
def _record(db: Session, run: ForwardRun, bar_t: datetime, bar: dict[str, Any], d: dict[str, Any], decided_at: datetime,
            outcome: str, detail: str | None = None) -> ForwardDecision:
    seq = run.seq + 1
    close_t = bar_t + tf_delta(run.timeframe)
    body = {"run_id": str(run.id), "seq": seq, "bar_time": _iso(bar_t), "bar_close_time": _iso(close_t), "bar": bar,
            "data_source": run.data_source, "data_class": run.data_class, "mode": run.mode, "action": d["action"],
            "reasons": d.get("reasons", []), "reference_price": _num(d.get("reference")),
            "stop": d.get("stop"), "target": d.get("target"), "decided_at": _iso(decided_at), "prev": run.chain_sha256}
    sha = canonical_sha256(body)
    row = ForwardDecision(run_id=run.id, seq=seq, bar_time=bar_t, bar_close_time=close_t, bar=bar | {"stop": d.get("stop"),
                          "target": d.get("target")}, data_source=run.data_source, data_class=run.data_class, action=d["action"],
                          reasons=d.get("reasons", []), reference_price=d.get("reference"), decided_at=decided_at,
                          outcome=outcome, outcome_detail=detail, prev_sha256=run.chain_sha256, record_sha256=sha)
    db.add(row)
    db.flush()  # UNIQUE(run_id, bar_time) / (run_id, seq): a concurrent duplicate fails here
    run.seq, run.chain_sha256 = seq, sha
    return row


def verify_chain(db: Session, run: ForwardRun) -> dict[str, Any]:
    prev = run.config_sha256
    rows = list(db.scalars(select(ForwardDecision).where(ForwardDecision.run_id == run.id).order_by(ForwardDecision.seq)))
    for i, r in enumerate(rows, start=1):
        stop = (r.bar or {}).get("stop")
        target = (r.bar or {}).get("target")
        bar = {k: v for k, v in (r.bar or {}).items() if k not in ("stop", "target")}
        body = {"run_id": str(run.id), "seq": r.seq, "bar_time": _iso(_aware(r.bar_time)), "bar_close_time": _iso(_aware(r.bar_close_time)),
                "bar": bar, "data_source": r.data_source, "data_class": r.data_class, "mode": run.mode, "action": r.action,
                "reasons": r.reasons, "reference_price": _num(r.reference_price), "stop": stop, "target": target,
                "decided_at": _iso(_aware(r.decided_at)), "prev": prev}
        if r.seq != i or r.prev_sha256 != prev or canonical_sha256(body) != r.record_sha256:
            return {"valid": False, "broken_at_seq": r.seq, "decisions": len(rows)}
        prev = r.record_sha256
    return {"valid": prev == run.chain_sha256, "broken_at_seq": None if prev == run.chain_sha256 else len(rows),
            "decisions": len(rows)}


def _num(v: Any) -> str | None:
    """Canonical decimal text (no exponent, no trailing zeros): identical before and after a database round trip."""
    if v is None:
        return None
    return format(D(str(v)).normalize(), "f")


def _open_trade(db: Session, run: ForwardRun) -> ForwardTrade | None:
    return db.scalars(select(ForwardTrade).where(ForwardTrade.run_id == run.id, ForwardTrade.status == "OPEN")).first()


def _equity_before(db: Session, run: ForwardRun) -> Decimal:
    closed = db.scalars(select(ForwardTrade.net_pnl).where(ForwardTrade.run_id == run.id, ForwardTrade.status == "CLOSED"))
    return D(str(run.initial_equity)) + sum((D(str(x)) for x in closed if x is not None), D(0))


def _finalize(db: Session, user: User, run: ForwardRun, tr: ForwardTrade, pos: Position, exit_spread: Decimal | None,
              exit_slippage: Decimal | None, exit_time: datetime, exit_decision: ForwardDecision | None) -> None:
    """Record the result of a closed paper position. Swap: (exit date - entry date) UTC nights x the spec's swap rate
    (rollover at 00:00 UTC is an assumption - owner decision, KNOWN_ISSUES #41), booked as a SWAP ledger entry."""
    acc = db.get(TradingAccount, run.account_id)
    assert acc is not None
    sm = T._money(db, user, T.spec_for(db, user, run.symbol, acc), acc)
    nights = max(0, (exit_time.astimezone(UTC).date() - _aware(tr.entry_time).astimezone(UTC).date()).days)  # type: ignore[union-attr]
    rate = (sm.swap_long if tr.side == "BUY" else sm.swap_short) or D(0)
    swap = (rate * D(tr.volume) * nights).quantize(D("0.01"))
    if swap:
        db.add(LedgerEntry(account_id=acc.id, entry_type="SWAP", amount=swap, currency=acc.currency, data_source="PAPER",
                           verification="UNVERIFIED", reference=f"forward run {run.id} position {pos.id}", position_id=pos.id,
                           note=f"{nights} night(s) x {rate} per lot (rollover 00:00 UTC assumed)"))
    realized = D(str(pos.realized_pnl or 0))
    comm = D(str(pos.commission or 0))
    spread_cost = ((D(str(tr.entry_spread)) + (exit_spread or D(0))) / 2 * D(tr.volume) * sm.vpu).quantize(D("0.01"))
    tr.status, tr.exit_time, tr.exit_price = "CLOSED", exit_time, pos.close_price
    tr.exit_spread, tr.exit_slippage, tr.exit_reason = exit_spread, exit_slippage, pos.close_reason
    tr.gross_pnl, tr.commission, tr.swap = realized + comm, comm, swap
    tr.spread_cost, tr.net_pnl = spread_cost, realized + swap
    tr.exit_decision_id = exit_decision.id if exit_decision else None
    tr.record_sha256 = canonical_sha256(trade_out(tr))


def trade_out(t: ForwardTrade) -> dict[str, Any]:
    f = _num
    return {"id": str(t.id), "side": t.side, "volume": f(t.volume), "status": t.status,
            "entry_time": _iso(_aware(t.entry_time)), "entry_price": f(t.entry_price), "entry_reference": f(t.entry_reference),
            "entry_spread": f(t.entry_spread), "entry_slippage": f(t.entry_slippage), "stop_loss": f(t.stop_loss),
            "take_profit": f(t.take_profit), "exit_time": _iso(_aware(t.exit_time)), "exit_price": f(t.exit_price),
            "exit_spread": f(t.exit_spread), "exit_slippage": f(t.exit_slippage), "exit_reason": t.exit_reason,
            "gross_pnl": f(t.gross_pnl), "commission": f(t.commission), "swap": f(t.swap), "spread_cost": f(t.spread_cost),
            "net_pnl": f(t.net_pnl), "equity_before": f(t.equity_before), "bars_held": t.bars_held,
            "order_id": str(t.order_id), "position_id": str(t.position_id),
            "entry_decision_id": str(t.entry_decision_id),
            "exit_decision_id": str(t.exit_decision_id) if t.exit_decision_id else None}


# ---------------------------------------------------------------------------------------------- locking
_locks: dict[UUID, threading.Lock] = {}
_locks_guard = threading.Lock()


def _proc_lock(run_id: UUID) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(run_id, threading.Lock())


def _lock_run(db: Session, run: ForwardRun) -> None:
    db.execute(update(ForwardRun).where(ForwardRun.id == run.id).values(lock_version=ForwardRun.lock_version + 1)
               .execution_options(synchronize_session=False))
    db.refresh(run)


# test hook: raise between placing an order and recording the trade (crash simulation)
_after_order_hook: Any = None


def step(db: Session, user: User, run: ForwardRun, max_bars: int = 500) -> dict[str, Any]:
    lk = _proc_lock(run.id)
    if not lk.acquire(blocking=False):
        return {"busy": True, "processed": 0}
    try:
        _lock_run(db, run)
        if run.status != "RUNNING":
            db.commit()
            return {"busy": False, "processed": 0, "status": run.status}
        try:
            defn = _defn(run, db)
        except ForwardError as e:
            run.status, run.last_error = "ERROR", e.message
            db.commit()
            raise
        try:
            res = _step_replay(db, user, run, defn, max_bars) if run.mode == "REPLAY" else _step_live(db, user, run, defn, max_bars)
        except IntegrityError:
            db.rollback()  # another worker recorded this bar first: nothing is duplicated
            return {"busy": True, "processed": 0, "conflict": True}
        run.last_step_at = datetime.now(UTC)
        db.commit()
        return res | {"status": run.status, "cursor_bar_time": _iso(_aware(run.cursor_bar_time))}
    finally:
        lk.release()


# ---------------------------------------------------------------------------------------------- REPLAY
def _replay_candles(db: Session, run: ForwardRun) -> list[Candle]:
    rows = db.scalars(select(MarketCandle).where(MarketCandle.dataset_id == run.dataset_id).order_by(MarketCandle.t))
    return [Candle(_aware(r.t), float(r.o), float(r.h), float(r.l), float(r.c)) for r in rows]  # type: ignore[arg-type]


def _replay_quote(run: ForwardRun, acc: TradingAccount, open_px: Decimal, side: str, at: datetime) -> R.ReplayQuote:
    half, slip = D(run.config["spread"]) / 2, D(run.config["slippage"])
    bid, ask = open_px - half, open_px + half
    if side == "BUY":
        ask += slip
    else:
        bid -= slip
    return R.ReplayQuote(acc.id, run.symbol, bid, ask, at)


def _execute_entry(db: Session, user: User, run: ForwardRun, acc: TradingAccount, dec: ForwardDecision, side: str,
                   px_est: Decimal, spread: Decimal, slip: Decimal, at: datetime, allowed: tuple[str, ...]) -> ForwardTrade | None:
    stop, target = dec.bar["stop"], dec.bar.get("target")
    sl, tp = levels(side, px_est, stop, target)
    req = T.OrderRequest(account_id=acc.id, symbol=run.symbol, side=side, order_type="MARKET", volume=D(run.config["volume"]),
                         idempotency_key=f"fwd:{run.id}:{dec.seq}", stop_loss=sl, take_profit=tp, strategy_id=run.strategy_id)
    try:
        res = T.place_order(db, user, req, allowed_quote_qualities=allowed)
    except T.TradingError as e:
        db.rollback()
        _lock_run(db, run)
        dec = db.get(ForwardDecision, dec.id)  # type: ignore[assignment]
        dec.outcome, dec.outcome_detail, dec.executed_at = "REJECTED", f"{e.code}: {e.message}", at
        return None
    if _after_order_hook is not None:
        _after_order_hook()
    _lock_run(db, run)
    dec = db.get(ForwardDecision, dec.id)  # type: ignore[assignment]
    o = res["order"]
    if o["status"] != "FILLED":
        dec.outcome, dec.outcome_detail, dec.executed_at = "REJECTED", o.get("reason") or o["status"], at
        dec.order_id = UUID(o["id"])
        return None
    existing = db.scalars(select(ForwardTrade).where(ForwardTrade.entry_decision_id == dec.id)).first()
    if existing is not None:  # recovered after a crash: the trade was recorded already
        return existing
    fill = D(o["executed_price"])
    tr = ForwardTrade(run_id=run.id, entry_decision_id=dec.id, order_id=UUID(o["id"]), position_id=UUID(o["position_id"]),
                      side=side, volume=D(o["volume"]), status="OPEN", entry_time=at, entry_price=fill,
                      entry_reference=D(str(dec.reference_price)), entry_spread=spread, entry_slippage=slip,
                      stop_loss=D(o["stop_loss"]) if o["stop_loss"] else None,
                      take_profit=D(o["take_profit"]) if o["take_profit"] else None, equity_before=_equity_before(db, run))
    db.add(tr)
    dec.outcome, dec.executed_at, dec.order_id = "EXECUTED", at, UUID(o["id"])
    db.flush()
    return tr


def _close_trade(db: Session, user: User, run: ForwardRun, acc: TradingAccount, tr: ForwardTrade, price: Decimal, reason: str,
                 at: datetime, spread: Decimal | None, slip: Decimal | None, exit_dec: ForwardDecision | None) -> None:
    pos = db.get(Position, tr.position_id)
    assert pos is not None
    if pos.status == "OPEN":
        T.close_position(db, user, acc, pos, reason, price, commit=False)
    _finalize(db, user, run, tr, pos, spread, slip, at, exit_dec)
    if exit_dec is not None:
        exit_dec.outcome, exit_dec.executed_at = "EXECUTED", at


def _step_replay(db: Session, user: User, run: ForwardRun, defn: StrategyDefinition, max_bars: int) -> dict[str, Any]:
    candles = _replay_candles(db, run)
    acc = db.get(TradingAccount, run.account_id)
    assert acc is not None
    cursor = _aware(run.cursor_bar_time)
    start = 0 if cursor is None else next((i for i, k in enumerate(candles) if k.t > cursor), len(candles))
    spread, slip = D(run.config["spread"]), D(run.config["slippage"])
    half = spread / 2
    processed = trades_opened = trades_closed = 0
    for i in range(start, min(len(candles), start + max_bars)):
        bar = candles[i]
        op, hi, lo = (D(str(x)).quantize(D("0.00001")) for x in (bar.o, bar.h, bar.l))
        state = dict(run.state or {})
        pending = state.get("pending")
        # 1) the action decided on the previous close executes at this bar's open (replay clock = bar open)
        if pending:
            pdec = db.get(ForwardDecision, UUID(pending["decision_id"]))
            assert pdec is not None
            if pending["type"] == "ENTER":
                side = pending["side"]
                rq = _replay_quote(run, acc, op, side, bar.t)
                px_est = rq.ask if side == "BUY" else rq.bid
                with R.replay_quote(rq):
                    tr = _execute_entry(db, user, run, acc, pdec, side, px_est, spread, slip, bar.t, ("REPLAY",))
                acc_r = db.get(TradingAccount, run.account_id)
                assert acc_r is not None
                acc = acc_r
                if tr is not None:
                    trades_opened += 1
            else:
                tr = _open_trade(db, run)
                if tr is not None:
                    rq = _replay_quote(run, acc, op, "SELL" if tr.side == "BUY" else "BUY", bar.t)
                    px = rq.bid if tr.side == "BUY" else rq.ask
                    with R.replay_quote(rq):
                        _close_trade(db, user, run, acc, tr, px, "SIGNAL", bar.t, spread, slip, pdec)
                    trades_closed += 1
            state = dict(run.state or {})
            state["pending"] = None
        # 2) intrabar stop / target on this bar (backtest rules: stop first; gaps fill at the open)
        tr = _open_trade(db, run)
        if tr is not None:
            sl = D(str(tr.stop_loss)) if tr.stop_loss is not None else None
            tp = D(str(tr.take_profit)) if tr.take_profit is not None else None
            exit_px: Decimal | None = None
            reason = ""
            if tr.side == "BUY":
                b_lo, b_hi, b_op = lo - half, hi - half, op - half
                if sl is not None and b_lo <= sl:
                    exit_px, reason = min(sl, b_op) - slip, "STOP_LOSS"
                elif tp is not None and b_hi >= tp:
                    exit_px, reason = (b_op if b_op >= tp else tp), "TAKE_PROFIT"
            else:
                a_lo, a_hi, a_op = lo + half, hi + half, op + half
                if sl is not None and a_hi >= sl:
                    exit_px, reason = max(sl, a_op) + slip, "STOP_LOSS"
                elif tp is not None and a_lo <= tp:
                    exit_px, reason = (a_op if a_op <= tp else tp), "TAKE_PROFIT"
            if exit_px is not None:
                at = bar.t  # the bar it happened in, labelled by its open time (as the backtest does): OHLC has no intrabar time
                rq = _replay_quote(run, acc, exit_px, "BUY", at)
                with R.replay_quote(rq):
                    _close_trade(db, user, run, acc, tr, exit_px, reason, at, spread,
                                 slip if reason == "STOP_LOSS" else D(0), None)
                trades_closed += 1
                tr = None
        # 3) decision on this bar's close, executed at the next bar's open
        close_t = bar.t + tf_delta(run.timeframe)
        held = int(state.get("bars_held", 0)) + 1 if tr is not None else 0
        d = decide(defn, candles[: i + 1], tr.side if tr is not None else None, held)
        bar_json = {"o": str(op), "h": str(hi), "l": str(lo), "c": str(D(str(bar.c)).quantize(D("0.00001"))), "provenance": run.data_class,
                    "replay": True}
        last = i == len(candles) - 1
        outcome = "PENDING" if d["action"] in ("ENTER_LONG", "ENTER_SHORT", "EXIT") else "RECORDED"
        if outcome == "PENDING" and last:
            outcome = "NOT_EXECUTED"
        dec = _record(db, run, bar.t, bar_json, d, close_t, outcome,
                      "dataset ended before the next bar" if outcome == "NOT_EXECUTED" else None)
        if tr is not None:
            tr.bars_held = held
        if outcome == "PENDING":
            state["pending"] = {"type": "EXIT" if d["action"] == "EXIT" else "ENTER", "decision_id": str(dec.id),
                                "side": d.get("side")}
        state["bars_held"] = held
        run.state, run.cursor_bar_time = state, bar.t
        processed += 1
        if last:
            tr = _open_trade(db, run)
            if tr is not None:  # end of data: close at the last close (labelled END_OF_DATA)
                c_px = D(str(bar.c)).quantize(D("0.00001"))
                px = c_px - half if tr.side == "BUY" else c_px + half
                rq = _replay_quote(run, acc, px, "BUY", close_t)
                with R.replay_quote(rq):
                    _close_trade(db, user, run, acc, tr, px, "END_OF_DATA", close_t, spread, D(0), None)
                trades_closed += 1
            run.status, run.stopped_at = "COMPLETED", datetime.now(UTC)
        db.commit()
        _lock_run(db, run)
    return {"processed": processed, "trades_opened": trades_opened, "trades_closed": trades_closed,
            "remaining_bars": max(0, len(candles) - (start + processed))}


# ---------------------------------------------------------------------------------------------- LIVE
def live_bars(db: Session, user: User, run: ForwardRun, now: datetime) -> list[dict[str, Any]]:
    """Closed bars from the provider's ticks (never ticks after `now`), each with the provenance set of its ticks."""
    span = tf_delta(run.timeframe) * MAX_LIVE_HISTORY_BARS
    rows = list(db.scalars(select(ProviderTick).where(ProviderTick.user_id == user.id, ProviderTick.symbol == run.symbol,
                                                      ProviderTick.provider_id == run.provider_id,
                                                      ProviderTick.received_timestamp >= now - span)))
    ticks: list[tuple[datetime, Decimal, str]] = []
    for t in rows:
        ts = _aware(t.source_timestamp or t.received_timestamp)
        px = t.last if t.last is not None else ((t.bid + t.ask) / 2 if t.bid is not None and t.ask is not None else None)
        if ts is not None and px is not None:
            ticks.append((ts, D(str(px)), t.provenance))
    bars = aggregate([(a, b) for a, b, _ in ticks], run.timeframe, now)
    prov: dict[datetime, set[str]] = {}
    from app.modules.market_data.timeseries import bar_open

    for ts, _, p in ticks:
        if ts <= now:
            prov.setdefault(bar_open(ts, run.timeframe), set()).add(p)
    return [{"bar": b, "provenance": sorted(prov.get(b.t, set()))} for b in bars if b.complete]


def _sync_live_exit(db: Session, user: User, run: ForwardRun) -> int:
    """A paper SL / TP fired by the paper engine closes the position on a live quote: record the trade's result."""
    tr = _open_trade(db, run)
    if tr is None:
        return 0
    pos = db.get(Position, tr.position_id)
    if pos is None or pos.status != "CLOSED":
        return 0
    _finalize(db, user, run, tr, pos, None, D(0), _aware(pos.closed_at) or datetime.now(UTC), None)  # type: ignore[arg-type]
    st = dict(run.state or {})
    st["bars_held"] = 0
    run.state = st
    return 1


def _recover_live(db: Session, user: User, run: ForwardRun) -> None:
    """After a crash / restart: a decision left PENDING either already has its paper order (idempotency key
    fwd:<run>:<seq>) - then the trade is recorded from it - or it never reached the order path, and is marked
    NOT_EXECUTED (the bar is now late; a forward test never trades after the fact)."""
    for dec in list(db.scalars(select(ForwardDecision).where(ForwardDecision.run_id == run.id, ForwardDecision.outcome == "PENDING"))):
        o = db.scalars(select(Order).where(Order.user_id == run.user_id, Order.idempotency_key == f"fwd:{run.id}:{dec.seq}")).first()
        if o is None:
            dec.outcome, dec.outcome_detail = "NOT_EXECUTED", "the process stopped before the order was placed; not retried late"
            continue
        dec.order_id, dec.executed_at = o.id, _aware(o.filled_at) or datetime.now(UTC)
        if o.status != "FILLED" or o.position_id is None:
            dec.outcome, dec.outcome_detail = "REJECTED", o.reason or o.status
            continue
        dec.outcome = "EXECUTED"
        if dec.action in ("ENTER_LONG", "ENTER_SHORT") and db.scalars(select(ForwardTrade).where(
                ForwardTrade.entry_decision_id == dec.id)).first() is None:
            db.add(ForwardTrade(run_id=run.id, entry_decision_id=dec.id, order_id=o.id, position_id=o.position_id, side=o.side,
                                volume=o.volume, status="OPEN", entry_time=dec.executed_at, entry_price=o.executed_price,
                                entry_reference=dec.reference_price, entry_spread=D(0), entry_slippage=D(0),
                                stop_loss=o.stop_loss, take_profit=o.take_profit, equity_before=_equity_before(db, run)))
    db.flush()


def _step_live(db: Session, user: User, run: ForwardRun, defn: StrategyDefinition, max_bars: int) -> dict[str, Any]:
    from app.services import market_feed

    try:
        T.process_market(db, user)  # paper SL / TP on live quotes first (the background loop does the same)
    except Exception:  # noqa: BLE001 - never block decisions on it; the loop retries
        db.rollback()
    _lock_run(db, run)
    _recover_live(db, user, run)
    closed = _sync_live_exit(db, user, run)
    now = market_feed.clock()
    tf = tf_delta(run.timeframe)
    allbars = live_bars(db, user, run, now)
    cursor = _aware(run.cursor_bar_time)
    decide_after = datetime.fromisoformat(run.state["decide_after"]) if (run.state or {}).get("decide_after") else run.started_at
    acc = db.get(TradingAccount, run.account_id)
    assert acc is not None
    processed = opened = 0
    max_delay = tf * int(run.config.get("max_decision_delay_bars", 1))
    for idx, item in enumerate(allbars):
        b = item["bar"]
        if processed >= max_bars:
            break
        if cursor is not None and b.t <= cursor:
            continue
        close_t = b.t + tf
        if decide_after is not None and close_t <= _aware(decide_after):  # type: ignore[operator]
            continue  # closed before the run started: warm-up history only
        bar_json = {"o": str(b.o), "h": str(b.h), "l": str(b.lo), "c": str(b.c), "ticks": b.ticks, "provenance": item["provenance"]}
        tr = _open_trade(db, run)
        state = dict(run.state or {})
        held = int(state.get("bars_held", 0)) + 1 if tr is not None else 0
        if item["provenance"] != [run.data_class]:
            d = {"action": "SKIPPED_INVALID", "reasons": [f"bar provenance {item['provenance']} != run data class {run.data_class}"]}
        elif now - close_t > max_delay:
            d = {"action": "SKIPPED_LATE", "reasons": [f"bar closed {int((now - close_t).total_seconds())}s ago (> "
                                                        f"{int(max_delay.total_seconds())}s): not traded after the fact"]}
        else:
            history = [Candle(x["bar"].t, float(x["bar"].o), float(x["bar"].h), float(x["bar"].lo), float(x["bar"].c))
                       for x in allbars[: idx + 1]]
            d = decide(defn, history, tr.side if tr is not None else None, held)
        executes = d["action"] in ("ENTER_LONG", "ENTER_SHORT", "EXIT")
        dec = _record(db, run, b.t, bar_json, d, datetime.now(UTC), "PENDING" if executes else "RECORDED")
        run.cursor_bar_time = b.t
        state["bars_held"] = held
        run.state = state
        db.commit()  # the decision is durable BEFORE any order is attempted
        _lock_run(db, run)
        processed += 1
        if d["action"] in ("ENTER_LONG", "ENTER_SHORT"):
            qc = R.current_quote(db, user, run.symbol, R.risk_config(db, user))
            if not qc.valid or qc.data_quality != run.data_class:
                dec = db.get(ForwardDecision, dec.id)  # type: ignore[assignment]
                dec.outcome, dec.executed_at = "REJECTED", datetime.now(UTC)
                dec.outcome_detail = f"no fresh {run.data_class} quote to fill on ({qc.status}, {qc.data_quality}): {qc.reason or ''}"
            else:
                assert qc.bid is not None and qc.ask is not None
                px = qc.ask if d["side"] == "BUY" else qc.bid
                tr = _execute_entry(db, user, run, acc, dec, str(d["side"]), px, qc.ask - qc.bid, D(0), datetime.now(UTC),
                                    (run.data_class,))
                if tr is not None:
                    opened += 1
                    st = dict(run.state or {})
                    st["bars_held"] = 0
                    run.state = st
        elif d["action"] == "EXIT" and tr is not None:
            qc = R.current_quote(db, user, run.symbol, R.risk_config(db, user))
            dec = db.get(ForwardDecision, dec.id)  # type: ignore[assignment]
            if not qc.valid or qc.data_quality != run.data_class:
                dec.outcome, dec.executed_at = "REJECTED", datetime.now(UTC)
                dec.outcome_detail = f"no fresh {run.data_class} quote to close on ({qc.status}); SL / TP stay active"
            else:
                assert qc.bid is not None and qc.ask is not None
                px = qc.bid if tr.side == "BUY" else qc.ask
                _close_trade(db, user, run, acc, tr, px, "SIGNAL", datetime.now(UTC), qc.ask - qc.bid, D(0), dec)
                closed += 1
                st = dict(run.state or {})
                st["bars_held"] = 0
                run.state = st
        db.commit()
        _lock_run(db, run)
    return {"processed": processed, "trades_opened": opened, "trades_closed": closed}


# ---------------------------------------------------------------------------------------------- report / comparison
def run_out(run: ForwardRun) -> dict[str, Any]:
    return {"id": str(run.id), "name": run.name, "mode": run.mode, "status": run.status,
            "label": "REPLAY - historical dataset, not live" if run.mode == "REPLAY" else "LIVE forward (paper)",
            "strategy_id": str(run.strategy_id), "strategy_version_id": str(run.strategy_version_id),
            "strategy_version": run.strategy_version, "strategy_definition_sha256": run.strategy_definition_sha256,
            "symbol": run.symbol, "timeframe": run.timeframe, "provider_id": run.provider_id,
            "dataset_id": str(run.dataset_id) if run.dataset_id else None, "data_source": run.data_source,
            "data_class": run.data_class, "account_id": str(run.account_id), "config": run.config,
            "config_sha256": run.config_sha256, "engine_version": run.engine_version,
            "initial_equity": _num(run.initial_equity), "cursor_bar_time": _iso(_aware(run.cursor_bar_time)),
            "decisions": run.seq, "chain_sha256": run.chain_sha256, "last_error": run.last_error,
            "created_at": _iso(_aware(run.created_at)), "started_at": _iso(_aware(run.started_at)),
            "stopped_at": _iso(_aware(run.stopped_at)), "last_step_at": _iso(_aware(run.last_step_at))}


def decision_out(r: ForwardDecision) -> dict[str, Any]:
    return {"id": str(r.id), "seq": r.seq, "bar_time": _iso(_aware(r.bar_time)), "data_timestamp": _iso(_aware(r.bar_close_time)),
            "bar": r.bar, "data_source": r.data_source, "data_class": r.data_class, "action": r.action, "reasons": r.reasons,
            "reference_price": _num(r.reference_price), "decided_at": _iso(_aware(r.decided_at)), "outcome": r.outcome,
            "outcome_detail": r.outcome_detail, "executed_at": _iso(_aware(r.executed_at)),
            "order_id": str(r.order_id) if r.order_id else None, "record_sha256": r.record_sha256, "prev_sha256": r.prev_sha256}


def report(db: Session, run: ForwardRun) -> dict[str, Any]:
    trades = list(db.scalars(select(ForwardTrade).where(ForwardTrade.run_id == run.id).order_by(ForwardTrade.entry_time)))
    closed = [t for t in trades if t.status == "CLOSED"]
    first = db.scalars(select(ForwardDecision.bar_time).where(ForwardDecision.run_id == run.id)
                       .order_by(ForwardDecision.seq).limit(1)).first()
    last = db.scalars(select(ForwardDecision.bar_close_time).where(ForwardDecision.run_id == run.id)
                      .order_by(ForwardDecision.seq.desc()).limit(1)).first()
    ct = [FM.ClosedTrade(D(str(t.net_pnl)), D(str(t.equity_before)), _aware(t.entry_time), _aware(t.exit_time),  # type: ignore[arg-type]
                         D(str(t.entry_slippage or 0)) + D(str(t.exit_slippage or 0)), D(str(t.commission or 0)),
                         D(str(t.swap or 0)), D(str(t.spread_cost or 0))) for t in closed]
    m = FM.report(ct, D(str(run.initial_equity)), _aware(first), _aware(last))
    if run.mode == "REPLAY":
        m["warnings"].append("REPLAY: decisions were made on a stored historical dataset, not on live market data.")
    if run.data_class not in ("REAL", "PROVIDER_VERIFIED", "USER_VERIFIED"):
        m["warnings"].append(f"Data class {run.data_class}: not verified real market data.")
    open_n = len(trades) - len(closed)
    out_trades = [trade_out(t) for t in trades]
    result_sha = canonical_sha256({"metrics": {k: v for k, v in m.items() if k != "warnings"}, "trades": out_trades})
    return {"run": run_out(run), "metrics": m, "open_trades": open_n, "trades": out_trades, "result_sha256": result_sha,
            "chain": verify_chain(db, run), "period": {"from": _iso(_aware(first)), "to": _iso(_aware(last))}}


COMPARE_KEYS = [  # (forward key, backtest key)
    ("trade_count", "total_trades"), ("win_rate", "win_rate"), ("profit_factor", "profit_factor"),
    ("expectancy", "expectancy"), ("net_profit", "net_profit"), ("average_win", "average_win"),
    ("average_loss", "average_loss"), ("max_drawdown", "max_drawdown"),
]


def compare(db: Session, user: User, run: ForwardRun, backtest_id: UUID) -> dict[str, Any]:
    """Side by side, never merged: forward figures come only from forward_trades, backtest figures only from the stored
    backtest summary. Mismatched strategy / symbol / timeframe / data class are warned about, not hidden."""
    bt = db.get(BacktestRun, backtest_id)
    if bt is None or bt.user_id != user.id:
        raise ForwardError("NOT_FOUND", "backtest not found", 404)
    fr = report(db, run)
    bm = (bt.summary or {}).get("metrics", {})
    rows = []
    for fk, bk in COMPARE_KEYS:
        fv, bv = fr["metrics"].get(fk), bm.get(bk)
        diff = None
        try:
            if fv is not None and bv is not None:
                diff = str((D(str(fv)) - D(str(bv))).quantize(D("0.0001")))
        except Exception:  # noqa: BLE001
            diff = None
        rows.append({"metric": fk, "forward": fv, "backtest": bv, "difference": diff})
    warnings = []
    if bt.strategy_version_id != run.strategy_version_id:
        warnings.append("Different strategy versions: the comparison is not like for like.")
    if bt.symbol != run.symbol or bt.timeframe != run.timeframe:
        warnings.append(f"Backtest is {bt.symbol} {bt.timeframe}, forward is {run.symbol} {run.timeframe}.")
    if (bt.data_class or bt.data_source) != run.data_class:
        warnings.append(f"Data classes differ: backtest {bt.data_class or bt.data_source}, forward {run.data_class}.")
    warnings += [f"forward: {w}" for w in fr["metrics"]["warnings"]]
    warnings += [f"backtest: {w}" for w in (bt.summary or {}).get("warnings", [])]
    return {"forward": {"run_id": str(run.id), "mode": run.mode, "data_class": run.data_class, "metrics": fr["metrics"],
                        "result_sha256": fr["result_sha256"]},
            "backtest": {"id": str(bt.id), "data_class": bt.data_class or bt.data_source, "engine_version": bt.engine_version,
                         "metrics": bm, "result_sha256": bt.result_sha256, "created_at": _iso(_aware(bt.created_at))},
            "rows": rows, "warnings": warnings,
            "note": "Forward and backtest results are stored in separate tables and are never merged."}


# ---------------------------------------------------------------------------------------------- background loop
def run_once() -> dict[str, int]:
    from sqlalchemy.orm import sessionmaker

    from app.database.session import get_engine

    maker = sessionmaker(bind=get_engine(), expire_on_commit=False)
    done = 0
    with maker() as db:
        ids = list(db.scalars(select(ForwardRun.id).where(ForwardRun.status == "RUNNING", ForwardRun.mode == "LIVE")))
    for rid in ids:
        with maker() as db:
            run = db.get(ForwardRun, rid)
            user = db.get(User, run.user_id) if run else None
            if run is None or user is None:
                continue
            try:
                step(db, user, run)
                done += 1
            except Exception:  # noqa: BLE001 - keep the loop alive
                db.rollback()
                log.exception("forward step failed for run %s", rid)
    return {"runs": done}


async def loop(interval: float, stop: Any) -> None:
    import asyncio

    while not stop.is_set():
        try:
            await asyncio.to_thread(run_once)
        except Exception:  # noqa: BLE001 - e.g. database not migrated yet; the next pass retries
            log.exception("forward pass failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            pass


def pending_order_ids(db: Session, run: ForwardRun) -> list[str]:
    return [str(x) for x in db.scalars(select(Order.id).where(Order.user_id == run.user_id, Order.idempotency_key.like(f"fwd:{run.id}:%")))]
