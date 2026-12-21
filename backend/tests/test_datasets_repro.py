"""Increment 4: historical data store, data classes, data-quality report, and backtest reproducibility."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from app.modules.backtesting.engine import Candle
from app.modules.market_data.store import candles_sha256, validate
from tests.test_phase1_api import H

MON = datetime(2026, 1, 5, tzinfo=UTC)  # a Monday


def _series(n: int, start: datetime = MON, skip: set[int] | None = None, step_h: int = 1) -> list[Candle]:
    out, t, p = [], start, 2000.0
    for i in range(n):
        if not (skip and i in skip):
            p += (1 if (i // 7) % 2 == 0 else -1) * 0.75
            out.append(Candle(t, p, p + 1.0, p - 1.0, p + 0.25))
        t += timedelta(hours=step_h)
    return out


def _csv(candles: list[Candle]) -> str:
    rows = ["time,open,high,low,close"] + [f"{k.t.strftime('%Y-%m-%d %H:%M')},{k.o},{k.h},{k.l},{k.c}" for k in candles]
    return "\n".join(rows)


def test_validation_separates_weekend_and_real_gaps_and_timeframe_mismatch() -> None:
    # Mon 00:00 .. 140 hourly bars (crosses Sat/Sun) with bar 10 missing (a Monday gap)
    v = validate(_series(140, skip={10}), "H1")
    assert v["gaps_other"] == 1 and v["gap_examples"][0][0].startswith("2026-01-05T09")
    assert v["timeframe_matches"] is True
    assert validate(_series(120), "M15")["timeframe_matches"] is False
    weekend = [k for k in _series(200) if k.t.weekday() < 5]  # remove Sat/Sun bars
    vw = validate(weekend, "H1")
    assert vw["gaps_weekend"] == 1 and vw["gaps_other"] == 0


def test_canonical_hash_is_stable_and_sensitive() -> None:
    a = _series(100)
    assert candles_sha256(a) == candles_sha256(list(a))
    b = list(a)
    b[50] = Candle(b[50].t, b[50].o, b[50].h, b[50].l, b[50].c + 0.01)
    assert candles_sha256(a) != candles_sha256(b)


def _ema_version(c) -> str:  # type: ignore[no-untyped-def]
    return next(r["version_id"] for r in c.get("/api/v1/strategies", headers=H).json() if r["name"] == "EMA Trend Cross")


def test_dataset_import_classes_dedupe_and_reads(db_client) -> None:  # type: ignore[no-untyped-def]
    c, data = db_client, _csv(_series(300, skip={20}))
    base = {"symbol": "XAUUSD", "timeframe": "H1", "source_label": "unit test fixture", "csv": data}
    assert c.post("/api/v1/datasets", json=base, headers=H).status_code == 422  # data_class is mandatory
    r = c.post("/api/v1/datasets", json=base | {"data_class": "FIXTURE"}, headers=H)
    assert r.status_code == 201, r.text
    ds = r.json()
    assert ds["data_class"] == "FIXTURE" and ds["bar_count"] == 299 and ds["validation"]["gaps_other"] == 1
    again = c.post("/api/v1/datasets", json=base | {"data_class": "FIXTURE"}, headers=H).json()
    assert again["duplicate"] is True and again["id"] == ds["id"]
    assert c.post("/api/v1/datasets", json=base | {"data_class": "REAL"}, headers=H).status_code == 409  # one class per content
    candles = c.get(f"/api/v1/datasets/{ds['id']}/candles?limit=3", headers=H).json()["candles"]
    assert len(candles) == 3 and candles[0]["t"].startswith("2026-01-05T00:00")
    demo = c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": "H1", "bars": 500}, headers=H).json()
    assert demo["data_class"] == "DEMO" and "synthetic" in demo["source_label"]
    assert {d["data_class"] for d in c.get("/api/v1/datasets", headers=H).json()} == {"DEMO", "FIXTURE"}


def test_backtest_on_dataset_is_labelled_and_reproducible(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": "H1", "bars": 1500}, headers=H).json()
    body = {
        "strategy_version_id": _ema_version(c),
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "data_source": "DATASET",
        "dataset_id": ds["id"],
        "contract_size": "100",
        "spread": "0.3",
        "monte_carlo_runs": 200,
    }
    r1 = c.post("/api/v1/backtests", json=body, headers=H).json()
    r2 = c.post("/api/v1/backtests", json=body, headers=H).json()
    assert r1["data_class"] == "DEMO" and r1["reproducibility"]["data_sha256"] == ds["data_sha256"]
    assert r1["reproducibility"]["result_sha256"] == r2["reproducibility"]["result_sha256"]  # deterministic incl. Monte Carlo
    rep = c.post(f"/api/v1/backtests/{r1['id']}/reproduce", headers=H).json()
    assert rep["reproducible"] is True and rep["data_match"] and rep["result_match"]
    # dataset used by a stored run cannot be deleted
    assert c.delete(f"/api/v1/datasets/{ds['id']}", headers=H).status_code == 409
    # tampering with stored candles is detected
    with c.engine.begin() as conn:
        conn.execute(text("UPDATE market_candles SET c = c + 1 WHERE t = (SELECT MIN(t) FROM market_candles)"))
    bad = c.post(f"/api/v1/backtests/{r1['id']}/reproduce", headers=H).json()
    assert bad["data_match"] is False and bad["reproducible"] is False


def test_demo_run_reproducible_inline_csv_is_not(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    body = {"strategy_version_id": _ema_version(c), "bars": 800, "contract_size": "100", "monte_carlo_runs": 0}
    demo = c.post("/api/v1/backtests", json=body, headers=H).json()
    assert c.post(f"/api/v1/backtests/{demo['id']}/reproduce", headers=H).json()["reproducible"] is True
    inline = c.post("/api/v1/backtests", json=body | {"data_source": "CSV", "csv": _csv(_series(300))}, headers=H).json()
    assert inline["data_class"] == "UNDECLARED" and inline["reproducibility"]["reproducible_from_storage"] is False
    assert any("unclassified" in w for w in inline["warnings"])
    assert c.post(f"/api/v1/backtests/{inline['id']}/reproduce", headers=H).status_code == 409


def test_unused_dataset_can_be_deleted_and_mismatch_rejected(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": "H4", "bars": 300}, headers=H).json()
    body = {
        "strategy_version_id": _ema_version(c),
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "data_source": "DATASET",
        "dataset_id": ds["id"],
        "contract_size": "100",
    }
    assert c.post("/api/v1/backtests", json=body, headers=H).status_code == 422  # timeframe mismatch
    assert c.delete(f"/api/v1/datasets/{ds['id']}", headers=H).status_code == 204
    assert c.get(f"/api/v1/datasets/{ds['id']}", headers=H).status_code == 404
