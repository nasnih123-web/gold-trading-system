"""Increment 4: chart drawings persisted via the API (owner / account / symbol / timeframe scoping, validation,
optimistic concurrency) and SMC overlays for a stored dataset. Also run on PostgreSQL (test_inc04_05_postgres.py)."""

from __future__ import annotations

from pathlib import Path

from tests.conftest import TOKEN

H = {"X-GTS-Token": TOKEN}
FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "fixtures" / "fixture-xauusd-h1.csv"
T1, T2, T3 = "2026-01-05T10:00:00+00:00", "2026-01-06T10:00:00+00:00", "2026-01-07T10:00:00+00:00"

ALL_KINDS = {
    "horizontal_line": [{"p": 2010.5}], "price_label": [{"p": 2011}], "vertical_line": [{"t": T1}],
    "text": [{"t": T1, "p": 2005}], "trend_line": [{"t": T1, "p": 2000}, {"t": T2, "p": 2020}],
    "ray": [{"t": T1, "p": 2000}, {"t": T2, "p": 2010}], "rectangle": [{"t": T1, "p": 2000}, {"t": T2, "p": 2015}],
    "fib_retracement": [{"t": T1, "p": 1990}, {"t": T2, "p": 2030}], "sr_zone": [{"p": 1995}, {"p": 2000}],
    "fib_extension": [{"t": T1, "p": 1990}, {"t": T2, "p": 2030}, {"t": T3, "p": 2010}],
}


def _mk(c, kind, points, **kw):  # type: ignore[no-untyped-def]
    body = {"symbol": "XAUUSD", "timeframe": "H1", "kind": kind, "points": points} | kw
    return c.post("/api/v1/chart/drawings", json=body, headers=H)


def test_drawings_crud_all_kinds_persist_and_scope(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ids = {}
    for kind, pts in ALL_KINDS.items():
        r = _mk(c, kind, pts, text="note" if kind == "text" else None, style={"color": "#22aa88", "width": 3, "dash": "dashed"})
        assert r.status_code == 201, (kind, r.text)
        ids[kind] = r.json()["id"]
    rows = c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1", headers=H).json()
    assert {r["kind"] for r in rows} == set(ALL_KINDS)
    assert all(r["style"] == {"color": "#22aa88", "width": 3, "dash": "dashed"} for r in rows)
    # bound to symbol + timeframe
    assert c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H4", headers=H).json() == []
    assert c.get("/api/v1/chart/drawings?symbol=EURUSD&timeframe=H1", headers=H).json() == []
    # move (new points), recolour, hide, edit text
    tl = next(r for r in rows if r["kind"] == "trend_line")
    r = c.put(f"/api/v1/chart/drawings/{tl['id']}", json={"revision": tl["revision"], "points": [{"t": T2, "p": 2001}, {"t": T3, "p": 2021}],
                                                           "style": {"color": "#ff0000", "width": 1}, "visible": False}, headers=H)
    assert r.status_code == 200 and r.json()["revision"] == 2 and r.json()["visible"] is False
    assert r.json()["points"][0]["p"] == 2001 and r.json()["style"]["color"] == "#ff0000"
    # stale revision -> 409 (no lost update)
    assert c.put(f"/api/v1/chart/drawings/{tl['id']}", json={"revision": 1, "visible": True}, headers=H).status_code == 409
    visible = c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1&include_hidden=false", headers=H).json()
    assert tl["id"] not in {v["id"] for v in visible}
    # delete
    assert c.delete(f"/api/v1/chart/drawings/{ids['ray']}", headers=H).status_code == 204
    assert c.delete(f"/api/v1/chart/drawings/{ids['ray']}", headers=H).status_code == 404
    assert len(c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1", headers=H).json()) == len(ALL_KINDS) - 1


def test_drawing_validation(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    assert _mk(c, "trend_line", [{"t": T1, "p": 1}]).status_code == 422  # needs 2 points
    assert _mk(c, "vertical_line", [{"p": 1}]).status_code == 422  # needs a time
    assert _mk(c, "text", [{"t": T1, "p": 1}], text="  ").status_code == 422  # needs text
    assert _mk(c, "horizontal_line", [{"p": 1}], style={"color": "red"}).status_code == 422
    assert _mk(c, "horizontal_line", [{"p": 1}], style={"width": 50}).status_code == 422
    assert _mk(c, "horizontal_line", [{"p": 1}], timeframe="X9").status_code == 422
    assert _mk(c, "horizontal_line", [{"t": "2026-01-05T10:00:00", "p": 1}]).status_code == 422  # naive time
    assert _mk(c, "spiral", [{"p": 1}]).status_code == 422
    assert _mk(c, "horizontal_line", [{"p": 1}], symbol="XAU USD;drop").status_code == 422
    r = _mk(c, "horizontal_line", [{"p": 1}])
    d = r.json()
    assert c.put(f"/api/v1/chart/drawings/{d['id']}", json={"revision": 1, "points": []}, headers=H).status_code == 422


def test_drawings_are_owned_by_account(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = c.post("/api/v1/accounts", json={"alias": "Paper", "account_type": "PAPER", "currency": "USD", "initial_balance": "1000"},
                 headers=H).json()
    assert _mk(c, "horizontal_line", [{"p": 5}], account_id=acc["id"]).status_code == 201
    assert _mk(c, "horizontal_line", [{"p": 6}]).status_code == 201
    a = c.get(f"/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1&account_id={acc['id']}", headers=H).json()
    g = c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1", headers=H).json()
    assert [x["points"][0]["p"] for x in a] == [5] and [x["points"][0]["p"] for x in g] == [6]
    bogus = "00000000-0000-0000-0000-000000000001"
    assert _mk(c, "horizontal_line", [{"p": 7}], account_id=bogus).status_code == 404


def test_smc_endpoint_on_stored_fixture_dataset(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = c.post("/api/v1/datasets", json={"symbol": "XAUUSD", "timeframe": "H1", "data_class": "FIXTURE",
                                          "source_label": "repo fixture (synthetic)", "csv": FIXTURE.read_text(encoding="utf-8")},
                headers=H).json()
    r = c.get(f"/api/v1/chart/smc?dataset_id={ds['id']}&last=600", headers=H)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["heuristic"] is True and "not a trading signal" in j["disclaimer"]
    assert j["data_class"] == "FIXTURE" and j["bars_used"] == 600
    assert j["structure"] and j["fvg"] and "order_blocks" in j and j["sessions"]["available"]
    h4 = c.get(f"/api/v1/chart/smc?dataset_id={ds['id']}&timeframe=H4&detectors=fvg,structure", headers=H).json()
    assert h4["timeframe"] == "H4" and h4["source_timeframe"] == "H1" and "order_blocks" not in h4
    assert c.get(f"/api/v1/chart/smc?dataset_id={ds['id']}&timeframe=M5", headers=H).status_code == 422
    assert c.get(f"/api/v1/chart/smc?dataset_id={ds['id']}&detectors=magic", headers=H).status_code == 422
    asof = c.get(f"/api/v1/chart/smc?dataset_id={ds['id']}&last=20000&as_of=2026-01-06T00:30:00%2B00:00", headers=H).json()
    assert asof["bars_closed"] == 24  # 2026-01-05 00:00 .. 23:00 closed; the 00:00 bar of the 6th is still forming


def test_migration_0009_on_sqlite_upgrade_downgrade(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import os
    import sqlite3

    from alembic import command
    from alembic.config import Config

    from app.core.config import get_settings

    db = tmp_path / "m9.db"
    cfg = Config("alembic.ini")
    old = os.environ.get("GTS_DATABASE_URL")
    os.environ["GTS_DATABASE_URL"] = f"sqlite:///{db}"
    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "head")
        con = sqlite3.connect(db)
        assert {"kind", "points", "style", "visible", "revision", "account_id"} <= {r[1] for r in con.execute("pragma table_info(chart_drawings)")}
        assert {"graph_key", "version", "graph_sha256", "compile_status"} <= {r[1] for r in con.execute("pragma table_info(strategy_graphs)")}
        assert {"compiler_version", "source_sha256", "origin"} <= {r[1] for r in con.execute("pragma table_info(strategy_versions)")}
        con.close()
        command.downgrade(cfg, "0008_news")
        con = sqlite3.connect(db)
        names = {r[0] for r in con.execute("select name from sqlite_master")}
        assert "chart_drawings" not in names and "strategy_graphs" not in names
        assert "compiler_version" not in {r[1] for r in con.execute("pragma table_info(strategy_versions)")}
        con.close()
        command.upgrade(cfg, "head")
    finally:
        if old is None:
            os.environ.pop("GTS_DATABASE_URL", None)
        else:
            os.environ["GTS_DATABASE_URL"] = old
        get_settings.cache_clear()
