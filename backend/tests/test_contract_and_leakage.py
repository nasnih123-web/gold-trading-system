"""Increment 3: broker-agnostic contract maths, margin, and absence of look-ahead / data leakage."""

from datetime import datetime
from decimal import Decimal as D

from app.modules.backtesting.engine import BacktestConfig, Candle, run_backtest
from app.modules.instruments.contract import Spec, size_position
from app.modules.strategies.rules import TEMPLATES, StrategyDefinition, compute_series, eval_group
from app.services.demo_data import candles

# Values below are test fixtures, not broker facts.
GOLD_LIKE = Spec(
    contract_size=D("100"),
    tick_size=D("0.01"),
    tick_value=D("1"),
    min_volume=D("0.01"),
    volume_step=D("0.01"),
    max_volume=D("50"),
    leverage=D("100"),
    spread=D("0.30"),
    commission_per_lot_side=D("3.5"),
)


def test_incomplete_spec_is_unverified_and_gives_no_volume() -> None:
    r = size_position(Spec(contract_size=D("100")), D("10000"), D("2650"), D("2640"), D("1"))
    assert r.status == "INCOMPLETE_SPEC" and r.verification == "UNVERIFIED" and r.volume is None
    assert set(r.missing_fields) == {"tick_size", "tick_value", "min_volume", "volume_step"}


def test_hand_computed_size_includes_costs_and_rounds_down() -> None:
    # 10.00 price move = 1000 ticks * 1 = 1000 per lot; spread 0.30 = 30; commission 2 * 3.5 = 7 -> 1037 per lot
    r = size_position(GOLD_LIKE, D("10000"), D("2650"), D("2640"), D("1"))
    assert r.loss_per_lot_at_stop == D("1037")
    assert r.status == "OK" and r.volume == D("0.09")  # 100 / 1037 = 0.0964 -> floor 0.09
    assert r.risk_at_volume == D("93.33") and r.risk_pct_at_volume == D("0.93")
    assert r.margin_required == D("238.5")  # 0.09 * 100 * 2650 / 100
    assert r.verification == "UNVERIFIED"


def test_below_min_volume_is_never_upsized() -> None:
    r = size_position(GOLD_LIKE, D("500"), D("2650"), D("2640"), D("1"))
    assert r.status == "BELOW_MIN_VOLUME" and r.volume is None
    assert r.risk_pct_at_min_volume == D("2.07")  # 0.01 * 1037 / 500


def test_insufficient_margin_and_max_volume_cap() -> None:
    no_leverage = Spec(**{**GOLD_LIKE.__dict__, "leverage": D("1")})
    assert size_position(no_leverage, D("10000"), D("2650"), D("2640"), D("1")).status == "INSUFFICIENT_MARGIN"
    capped = Spec(**{**GOLD_LIKE.__dict__, "max_volume": D("0.05")})
    assert size_position(capped, D("10000"), D("2650"), D("2640"), D("1")).volume == D("0.05")


def test_different_tick_value_changes_size_proportionally() -> None:
    micro = Spec(**{**GOLD_LIKE.__dict__, "tick_value": D("0.1"), "commission_per_lot_side": D("0")})
    std = Spec(**{**GOLD_LIKE.__dict__, "commission_per_lot_side": D("0")})
    a = size_position(micro, D("10000"), D("2650"), D("2640"), D("1"))
    b = size_position(std, D("10000"), D("2650"), D("2640"), D("1"))
    assert a.loss_per_lot_at_stop == b.loss_per_lot_at_stop / 10  # type: ignore[operator]


def test_verified_flag_and_invalid_input() -> None:
    v = Spec(**{**GOLD_LIKE.__dict__, "verified": True})
    assert size_position(v, D("10000"), D("2650"), D("2640"), D("1")).verification == "USER_VERIFIED"
    assert size_position(v, D("10000"), D("2650"), D("2650"), D("1")).status == "INVALID_INPUT"


def _data(n: int) -> list[Candle]:
    return [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in candles("XAUUSD", "H1", n)]


def _cfg(**kw):  # type: ignore[no-untyped-def]
    base = dict(
        initial_capital=D("10000"),
        volume_lots=D("0.01"),
        contract_size=D("100"),
        spread=D("0.3"),
        slippage=D("0"),
        commission_per_lot=D("0"),
        oos_fraction=0.0,
        monte_carlo_runs=0,
    )
    base.update(kw)
    return BacktestConfig(**base)  # type: ignore[arg-type]


def test_tick_value_path_matches_contract_size_path() -> None:
    d, defn = _data(1500), StrategyDefinition.model_validate(TEMPLATES["EMA Trend Cross"])
    a = run_backtest(defn, d, _cfg())
    b = run_backtest(defn, d, _cfg(tick_size=D("0.01"), tick_value=D("1")))  # 1/0.01 = 100 = contract size
    assert [t.pnl for t in a.trades] == [t.pnl for t in b.trades] and a.trades


def test_fixed_volume_margin_check_skips_trades() -> None:
    d, defn = _data(1500), StrategyDefinition.model_validate(TEMPLATES["EMA Trend Cross"])
    r = run_backtest(defn, d, _cfg(initial_capital=D("1000"), leverage=D("1")))  # 0.01*100*~2650 = ~2650 > 1000
    assert r.trades == [] and r.skipped_margin > 0


CUT = 1200


def test_no_look_ahead_signals_and_trades_are_unchanged_by_future_bars() -> None:
    full = _data(2000)
    for name in TEMPLATES:
        defn = StrategyDefinition.model_validate(TEMPLATES[name])

        cols = lambda c: ([k.o for k in c], [k.h for k in c], [k.l for k in c], [k.c for k in c])  # noqa: E731
        s_full, s_cut = compute_series(defn, *cols(full)), compute_series(defn, *cols(full[:CUT]))
        for i in range(CUT):
            for g in (defn.entry_long, defn.entry_short):
                assert eval_group(s_full, g, i) == eval_group(s_cut, g, i), (name, i)
        closed_before = lambda r: [  # noqa: E731
            (t.entry_index, t.exit_index, t.pnl) for t in r.trades if t.exit_index < CUT - 1 and t.exit_reason != "END_OF_DATA"
        ]
        assert closed_before(run_backtest(defn, full, _cfg())) == closed_before(run_backtest(defn, full[:CUT], _cfg()))
