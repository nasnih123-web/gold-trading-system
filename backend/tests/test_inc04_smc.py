"""Increment 4: SMC detectors. Synthetic structured data (unit), the repo's provenance-labelled FIXTURE dataset
(integration; NOT real market data - real-provenance data is not in the repo), boundaries, repainting, look-ahead,
timeframe change and concurrent multi-symbol runs."""

from __future__ import annotations

import random
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.modules.backtesting.csv_import import parse_csv
from app.modules.backtesting.engine import Candle
from app.modules.smc import DISCLAIMER
from app.modules.smc.analyze import analyze
from app.modules.smc.common import closed_only, resample
from app.modules.smc.fvg import detect_fvg
from app.modules.smc.liquidity import detect_equal_levels, detect_sweeps
from app.modules.smc.order_blocks import detect_order_blocks
from app.modules.smc.structure import detect_structure
from app.modules.smc.swings import detect_swings
from app.modules.smc.zones import premium_discount, session_levels

T0 = datetime(2026, 1, 5, tzinfo=UTC)  # a Monday
FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "fixtures" / "fixture-xauusd-h1.csv"


def bars(rows: list[tuple[float, float, float, float]], step_h: float = 1, t0: datetime = T0) -> list[Candle]:
    return [Candle(t0 + timedelta(hours=i * step_h), o, h, lo, c) for i, (o, h, lo, c) in enumerate(rows)]


def path(prices: list[float], spread: float = 0.5) -> list[Candle]:
    """Candles whose close walks through `prices`; high/low extend `spread` beyond open/close."""
    rows, prev = [], prices[0]
    for p in prices:
        rows.append((prev, max(prev, p) + spread, min(prev, p) - spread, p))
        prev = p
    return bars(rows)


def random_walk(n: int, seed: int, start: float = 2000.0) -> list[Candle]:
    rnd = random.Random(seed)
    rows, p = [], start
    for _ in range(n):
        o = p
        c = o + rnd.gauss(0, 3)
        rows.append((o, max(o, c) + abs(rnd.gauss(0, 1.5)), min(o, c) - abs(rnd.gauss(0, 1.5)), c))
        p = c
    return bars(rows)


def core(e: dict) -> dict:
    return {k: v for k, v in e.items() if k not in ("state", "provisional")}


DETECTORS = {
    "swings": lambda cs: detect_swings(cs, 2),
    "structure": lambda cs: detect_structure(cs, 2),
    "fvg": lambda cs: detect_fvg(cs),
    "order_blocks": lambda cs: detect_order_blocks(cs, 2),
    "equal_levels": lambda cs: detect_equal_levels(cs, 2, 0.001),
    "sweeps": lambda cs: detect_sweeps(cs, 2),
    "premium_discount": lambda cs: premium_discount(cs, 2)["ranges"],
    "sessions": lambda cs: session_levels(cs, "H1")["sessions"],
}


# ------------------------------------------------------------------------------------------------ unit (synthetic)
def test_swings_fractal_definition_ties_and_confirmation() -> None:
    cs = bars([(1, 2, 0.5, 1), (1, 3, 0.5, 1), (1, 5, 0.5, 1), (1, 5, 0.5, 1), (1, 4, 0.5, 1), (1, 2, 0.4, 1), (1, 1.5, 0.3, 1)])
    highs = [s for s in detect_swings(cs, 2) if s["kind"] == "swing_high"]
    assert [(s["index"], s["confirmed_index"], s["price"]) for s in highs] == [(2, 4, 5)]  # tie -> earliest bar
    assert detect_swings(cs[:4], 2) == []  # bar 2 needs two closed bars after it
    with pytest.raises(ValueError):
        detect_swings(cs, 0)


def test_structure_hh_hl_bos_and_choch() -> None:
    up = [2000, 2004, 2008, 2005, 2002, 2006, 2011, 2015, 2010, 2007, 2012, 2018, 2022]
    down = [2016, 2010, 2004, 2008, 2011, 2006, 2000, 1996, 1999]
    ev = detect_structure(path(up + down), 2)
    labels = [(e["kind"], e["label"]) for e in ev if e["kind"].startswith("swing") and e["label"]]
    assert ("swing_high", "HH") in labels and ("swing_low", "HL") in labels
    breaks = [(e["kind"], e["direction"]) for e in ev if e["kind"] in ("bos", "choch")]
    assert breaks[0] == ("bos", "bullish")
    assert ("choch", "bearish") in breaks  # first bearish break after a bullish trend
    for e in ev:
        if e["kind"] in ("bos", "choch"):
            k = e["confirmed_index"]
            close = path(up + down)[k].c
            assert (close > e["level"]) if e["direction"] == "bullish" else (close < e["level"])


def test_wick_through_a_swing_is_a_sweep_not_a_break() -> None:
    rows = [(10, 10.5, 9.5, 10), (10, 11, 9.8, 10.5), (10.5, 12, 10, 11.5), (11.5, 11.8, 10.6, 11), (11, 11.2, 10.2, 10.5),
            (10.5, 12.6, 10.4, 11.9), (11.9, 12, 11, 11.2)]
    cs = bars(rows)
    assert [e for e in detect_structure(cs, 2) if e["kind"] in ("bos", "choch")] == []
    sw = detect_sweeps(cs, 2)
    assert [(e["direction"], e["level"], e["confirmed_index"]) for e in sw] == [("bearish", 12, 5)]


def test_fvg_bullish_bearish_states_and_min_size() -> None:
    rows = [(10, 11, 9.5, 10.8), (10.8, 13, 10.7, 12.9), (12.9, 14, 12, 13.8),  # bull gap [11, 12]
            (13.8, 14, 11.6, 11.8),  # trades into the gap -> MITIGATED
            (11.8, 12, 10.9, 11)]  # through the bottom -> FILLED
    f = detect_fvg(bars(rows))
    assert len(f) == 1 and f[0]["direction"] == "bullish" and (f[0]["bottom"], f[0]["top"]) == (11, 12)
    assert f[0]["state"]["status"] == "FILLED" and f[0]["state"]["fill_pct"] == 100
    assert detect_fvg(bars(rows[:4]))[0]["state"]["status"] == "MITIGATED"
    assert detect_fvg(bars(rows[:3]))[0]["state"] == {"status": "UNFILLED", "mitigated_at": None, "filled_at": None, "fill_pct": 0.0}
    assert detect_fvg(bars(rows), min_size=1.0) == []  # gap of exactly 1.0 is not > 1.0
    bear = [(20, 20.5, 19, 19.2), (19.2, 19.3, 17, 17.1), (17.1, 18, 16, 16.5)]
    b = detect_fvg(bars(bear))
    assert b[0]["direction"] == "bearish" and (b[0]["bottom"], b[0]["top"]) == (18, 19)
    touching = [(10, 11, 9, 10.5), (10.5, 12, 10.4, 11.9), (11.9, 12.5, 11, 12.2)]  # low[c] == high[a]: no gap
    assert detect_fvg(bars(touching)) == []


def test_order_block_formation_mitigation_and_invalidation() -> None:
    prices = [2000, 2004, 2008, 2005, 2002, 2006, 2011, 2015]
    cs = path(prices)
    obs = detect_order_blocks(cs, 2)
    assert obs, "a bullish break must form an order block"
    ob = obs[0]
    assert ob["direction"] == "bullish"
    c = cs[ob["index"]]
    assert c.c < c.o and (ob["bottom"], ob["top"]) == (c.l, c.h)
    assert all(not (cs[j].c < cs[j].o) for j in range(ob["index"] + 1, ob["break_index"]))  # it is the LAST down candle
    more = path(prices + [2009, 2001, 1990])  # falls back through the zone and closes below it
    st = next(o for o in detect_order_blocks(more, 2) if o["index"] == ob["index"])["state"]
    assert st["status"] == "INVALIDATED" and st["invalidated_at"]


def test_equal_highs_tolerance() -> None:
    prices = [2000, 2005, 2010, 2006, 2002, 2006, 2010.4, 2006, 2001]
    cs = path(prices)
    assert [e["kind"] for e in detect_equal_levels(cs, 2, 0.0003)] == ["equal_highs"]
    assert detect_equal_levels(cs, 2, 0.00001) == []


def test_premium_discount_and_session_levels() -> None:
    cs = path([2000, 2005, 2010, 2006, 2002, 1998, 2001, 2004, 2003])
    pd = premium_discount(cs, 2)["current"]
    assert pd and pd["low"] < pd["equilibrium"] < pd["high"]
    assert pd["zone"] == ("PREMIUM" if cs[-1].c > pd["equilibrium"] else "DISCOUNT")
    assert premium_discount(cs[:3], 2)["current"] is None
    day = [Candle(T0 + timedelta(hours=h), 1, 1 + h, 1 - h / 100, 1) for h in range(24)]
    s = session_levels(day, "H1")
    by = {e["session"]: e for e in s["sessions"]}
    assert set(by) == {"ASIA", "LONDON", "NEW_YORK"}
    assert by["ASIA"]["high"] == 9 and by["ASIA"]["bars"] == 9 and by["ASIA"]["confirmed_index"] == 8
    assert session_levels(day[:5], "H1")["sessions"] == []  # Asia still running: not reported
    prov = session_levels(day[:5], "H1", provisional=True)["sessions"]
    assert prov and prov[0]["provisional"] is True
    assert session_levels(day, "H4")["available"] is False
    assert session_levels(day, "H1", source_timezone="Asia/Tehran")["available"] is False


# ------------------------------------------------------------------------------------------------ boundaries
@pytest.mark.parametrize("name", list(DETECTORS))
def test_boundaries_empty_tiny_and_flat(name: str) -> None:
    fn = DETECTORS[name]
    assert fn([]) == [] and fn(bars([(1, 1, 1, 1)])) == []
    flat = bars([(5, 5, 5, 5)] * 50)
    assert [e for e in fn(flat) if e["kind"] != "session_range"] == []  # no structure in a flat market


def test_unsorted_input_is_rejected_and_unknown_detector() -> None:
    cs = random_walk(10, 1)
    with pytest.raises(ValueError):
        analyze(list(reversed(cs)), "H1")
    with pytest.raises(ValueError):
        analyze(cs, "H1", detectors=["astrology"])


# ------------------------------------------------------------------------------------------------ look-ahead / repaint
@pytest.mark.parametrize("name", list(DETECTORS))
@pytest.mark.parametrize("seed", [3, 11])
def test_no_lookahead_prefix_equals_full_run_filtered(name: str, seed: int) -> None:
    """For every prefix length k the detector sees bars [0, k) only and must report exactly the full-run events with
    confirmed_index < k (core fields identical). Detection never needs a bar after the confirmation bar."""
    cs = random_walk(220, seed)
    full = DETECTORS[name](cs)
    for k in range(0, len(cs) + 1, 7):
        pre = [core(e) for e in DETECTORS[name](cs[:k])]
        assert pre == [core(e) for e in full if e["confirmed_index"] < k], f"{name} differs at prefix {k}"


@pytest.mark.parametrize("name", ["fvg", "order_blocks"])
def test_no_repainting_state_only_moves_forward(name: str) -> None:
    cs = random_walk(260, 5)
    order = {"fvg": ["UNFILLED", "MITIGATED", "FILLED"], "order_blocks": ["ACTIVE", "MITIGATED", "INVALIDATED"]}[name]
    seen: dict[tuple, int] = {}
    for k in range(10, len(cs) + 1, 5):
        for e in DETECTORS[name](cs[:k]):
            key = (e["index"], e["direction"], e["confirmed_index"])
            rank = order.index(e["state"]["status"])
            assert rank >= seen.get(key, 0), f"{key} went backwards"
            seen[key] = rank


def test_closed_only_excludes_the_forming_bar_and_provisional_mode_flags_it() -> None:
    cs = path([2000, 2004, 2008, 2005, 2002, 2006, 2011, 2015])
    as_of = cs[-1].t + timedelta(minutes=30)  # last bar still forming
    p = closed_only(cs, "H1", as_of)
    assert p.closed_count == len(cs) - 1
    r = analyze(cs, "H1", as_of=as_of)
    assert r["bars_used"] == len(cs) - 1 and all(not e["provisional"] for e in r["structure"])
    assert all(e["confirmed_index"] < len(cs) - 1 for e in r["structure"] + r["fvg"])
    rp = analyze(cs, "H1", as_of=as_of, provisional=True)
    assert rp["bars_used"] == len(cs)
    assert any(e["provisional"] for e in rp["structure"] + rp["fvg"])
    assert rp["heuristic"] is True and rp["disclaimer"] == DISCLAIMER


# ------------------------------------------------------------------------------------------------ timeframe change
def test_timeframe_change_resample_is_complete_buckets_only_and_detectors_follow() -> None:
    cs = random_walk(24 * 6 + 2, 9)  # 6 days + 2 bars of a 7th H4 bucket
    h4 = resample(cs, "H1", "H4")
    assert len(h4) == 36  # the partial bucket at the end is not presented as a closed H4 bar
    for b in h4:
        assert b.t.hour % 4 == 0
        grp = [c for c in cs if b.t <= c.t < b.t + timedelta(hours=4)]
        assert (b.o, b.h, b.l, b.c) == (grp[0].o, max(c.h for c in grp), min(c.l for c in grp), grp[-1].c)
    r1, r4 = analyze(cs, "H1"), analyze(h4, "H4")
    assert r4["timeframe"] == "H4" and r4["bars_used"] == 36
    assert all(datetime.fromisoformat(e["time"]).hour % 4 == 0 for e in r4["fvg"] + r4["structure"])
    assert r1["fvg"] != r4["fvg"]
    assert r4["sessions"]["available"] is False
    with pytest.raises(ValueError):
        resample(cs, "H4", "H1")


# ------------------------------------------------------------------------------------------------ multi-symbol
def test_concurrent_multi_symbol_runs_are_independent() -> None:
    a, b = random_walk(400, 21, 2000), random_walk(400, 22, 30)
    seq = [analyze(a, "H1"), analyze(b, "H1")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        par = list(pool.map(lambda s: analyze(s, "H1"), [a, b] * 4))
    assert all(par[i] == seq[i % 2] for i in range(8))
    assert seq[0]["fvg"] != seq[1]["fvg"]


# ------------------------------------------------------------------------------------------------ integration
def test_integration_on_provenance_labelled_fixture_dataset() -> None:
    """docs/evidence/fixtures/fixture-xauusd-h1.csv is a labelled FIXTURE (synthetic), not real market data. It proves
    the detectors run end to end on a stored MT5-format file; real-data validation is NOT TESTED (no real dataset with
    provenance exists in the repo)."""
    cs = parse_csv(FIXTURE.read_text(encoding="utf-8"))
    assert len(cs) > 1000
    r = analyze(cs, "H1")
    assert r["structure"] and r["fvg"] and r["order_blocks"]
    assert r["sessions"]["available"] and r["premium_discount"]["current"]
    for k in (300, 900):
        part = analyze(cs[:k], "H1")
        assert [core(e) for e in part["fvg"]] == [core(e) for e in r["fvg"] if e["confirmed_index"] < k]
