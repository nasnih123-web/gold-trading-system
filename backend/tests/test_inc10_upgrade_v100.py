"""Increment 10: upgrade a REAL v1.0.0 database (schema 0005_v1_trading_core) to head on SQLite and PostgreSQL.

The fixtures in tests/fixtures/v1_0_0/ were produced by the v1.0.0 code itself (tag v1.0.0, commit 6972943) with
`generate_v1_0_0_db.py`: v1.0.0's own `alembic upgrade head`, then v1.0.0's API (contract spec, paper account, confirmed
risk limits, two filled paper orders - one closed, one open -, a VISUAL strategy version, a DEMO dataset, a stored
backtest). All values are FIXTURE / DEMO, not market data.

Checked after `alembic upgrade head` with the current code: every v1.0.0 row survives with its key values, orders get
their owner (`user_id`, #43), the current API reads the upgraded data (account balance, open position, strategies,
dataset hash, stored backtest), a new paper order passes the current risk engine, the audit log is append-only, and the
schema can go back down to 0005 and up again.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from tests.test_phase1_api import H

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures" / "v1_0_0"
V1_HEAD = "0005_v1_trading_core"
# row counts written by generate_v1_0_0_db.py (v1.0.0 code); audit_logs may only grow
V1_ROWS = {"users": 1, "app_settings": 1, "backtest_runs": 1, "contract_specs": 1, "instruments": 1, "ledger_entries": 2,
           "market_candles": 600, "market_datasets": 1, "notifications": 3, "orders": 2, "positions": 2,
           "risk_configurations": 1, "strategies": 3, "strategy_versions": 4, "trading_accounts": 1}
DATASET_SHA = "08a2c2c55271d0680cf35f4d3b7bfd5d6acc53d33cc234820b9889c154c1ef9e"
RESULT_SHA = "aa17434ffa4dd3bbacc98b82c5f5a5bdda9abbbee82f2c29e7ce22c7ff71096c"


def _cfg(url: str) -> Config:
    c = Config()
    c.set_main_option("script_location", str(ROOT / "alembic"))
    c.set_main_option("sqlalchemy.url", url)
    return c


def _head() -> str:
    head = ScriptDirectory.from_config(_cfg("sqlite://")).get_current_head()
    assert head
    return head


def _with_url(url: str):  # type: ignore[no-untyped-def]
    """alembic/env.py reads the URL from the settings, so point them at the upgrade DB for the duration."""
    from app.core.config import get_settings

    class _Ctx:
        def __enter__(self) -> None:
            self.old = os.environ.get("GTS_DATABASE_URL")
            os.environ["GTS_DATABASE_URL"] = url
            get_settings.cache_clear()

        def __exit__(self, *a: object) -> None:
            if self.old is None:
                os.environ.pop("GTS_DATABASE_URL", None)
            else:
                os.environ["GTS_DATABASE_URL"] = self.old
            get_settings.cache_clear()

    return _Ctx()


def _counts(eng: sa.Engine) -> dict[str, int]:
    with eng.connect() as c:
        return {t: c.execute(text(f'SELECT count(*) FROM "{t}"')).scalar_one() for t in [*V1_ROWS, "audit_logs"]}  # noqa: S608 - fixed table names from this test


def _client(eng: sa.Engine) -> TestClient:
    from app.database.session import get_session
    from app.main import create_app

    maker = sessionmaker(bind=eng, expire_on_commit=False)

    def override():  # type: ignore[no-untyped-def]
        with maker() as s:
            yield s

    application = create_app()
    application.dependency_overrides[get_session] = override
    return TestClient(application)


def _upgrade_and_verify(url: str) -> None:
    eng = create_engine(url)
    with eng.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == V1_HEAD
    before = _counts(eng)
    assert {k: v for k, v in before.items() if k != "audit_logs"} == V1_ROWS
    with eng.connect() as c:
        keys_before = sorted(r[0] for r in c.execute(text("SELECT idempotency_key FROM orders")))
        bal_before = float(c.execute(text("SELECT sum(amount) FROM ledger_entries")).scalar_one())
        ids_before = {t: {r[0] for r in c.execute(text(f"SELECT id FROM {t}"))} for t in ("positions", "ledger_entries", "orders")}  # noqa: S608 - fixed table names from this test

    with _with_url(url):
        command.upgrade(_cfg(url), "head")
    with eng.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == _head()
    after = _counts(eng)
    for t, n in V1_ROWS.items():
        assert after[t] == n, (t, n, after[t])  # nothing lost, nothing duplicated
    assert after["audit_logs"] >= before["audit_logs"]
    with eng.connect() as c:
        assert sorted(r[0] for r in c.execute(text("SELECT idempotency_key FROM orders"))) == keys_before
        owner = c.execute(text("SELECT id FROM users")).scalar_one()
        assert {r[0] for r in c.execute(text("SELECT user_id FROM orders"))} == {owner}  # #43 backfill
        assert float(c.execute(text("SELECT sum(amount) FROM ledger_entries")).scalar_one()) == bal_before
        assert c.execute(text("SELECT data_sha256 FROM market_datasets")).scalar_one() == DATASET_SHA
        stored = c.execute(text("SELECT result_sha256 FROM backtest_runs")).scalar_one()
        assert stored == RESULT_SHA
    for stmt in ("UPDATE audit_logs SET action = 'tampered'", "DELETE FROM audit_logs"):  # 0012 triggers on old rows too
        with pytest.raises(sa.exc.DBAPIError) as e, eng.begin() as c:
            c.execute(text(stmt))
        assert "append-only" in str(e.value)

    # the current application reads the upgraded data and keeps working on it
    cl = _client(eng)
    accs = cl.get("/api/v1/accounts", headers=H).json()
    assert len(accs) == 1 and accs[0]["alias"] == "Paper v1" and accs[0]["open_positions"] == 1
    assert float(accs[0]["balance"]) == bal_before  # v1.0.0 ledger: deposit + realized P&L of the closed position
    pos = cl.get("/api/v1/execution/positions?status=ALL", headers=H).json()
    assert sorted(p["status"] for p in pos) == ["CLOSED", "OPEN"]
    names = {s["name"] for s in cl.get("/api/v1/strategies", headers=H).json()}
    assert {"EMA Trend Cross", "RSI Mean Reversion", "Donchian Breakout"} <= names
    ds = cl.get("/api/v1/datasets", headers=H).json()
    assert len(ds) == 1 and ds[0]["data_sha256"] == DATASET_SHA and ds[0]["data_class"] == "DEMO"
    runs = cl.get("/api/v1/backtests", headers=H).json()
    runs = runs.get("items", runs) if isinstance(runs, dict) else runs
    assert len(runs) == 1
    cl.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2656.0", "ask": "2656.3", "source": "FIXTURE quote"}, headers=H)
    r = cl.post("/api/v1/execution/orders", headers=H, json={
        "account_id": accs[0]["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.05", "stop_loss": "2650",
        "take_profit": "2670", "idempotency_key": "after-upgrade-1"})
    assert r.status_code < 500, r.text
    body = r.json()
    status = body.get("order", {}).get("status") or body.get("error") or body.get("detail")
    print(f"[{eng.dialect.name}] new paper order after upgrade -> HTTP {r.status_code} {status}")
    assert status, body  # an explicit decision (FILLED or a named risk refusal), never a crash
    # replaying a v1.0.0 key is still an idempotent replay / conflict, never a second order
    r2 = cl.post("/api/v1/execution/orders", headers=H, json={
        "account_id": accs[0]["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2645",
        "take_profit": "2670", "idempotency_key": "v100-order-1"})
    assert r2.status_code in (200, 201, 409), r2.text
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM orders WHERE idempotency_key = 'v100-order-1'")).scalar_one() == 1

    # downgrade to the v1.0.0 schema and up again (rollback path); remove post-upgrade rows the old schema cannot hold
    with eng.begin() as c:
        for (oid,) in list(c.execute(text("SELECT id FROM orders"))):  # orders <-> positions reference each other
            if oid not in ids_before["orders"]:
                c.execute(text("UPDATE orders SET position_id = NULL WHERE id = :i"), {"i": oid})
        for t in ("positions", "ledger_entries", "orders"):
            for (rid,) in list(c.execute(text(f"SELECT id FROM {t}"))):  # noqa: S608 - fixed table names from this test
                if rid not in ids_before[t]:
                    c.execute(text(f"DELETE FROM {t} WHERE id = :i"), {"i": rid})  # noqa: S608 - fixed table names from this test
    eng.dispose()
    with _with_url(url):
        command.downgrade(_cfg(url), V1_HEAD)
        with eng.connect() as c:
            assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == V1_HEAD
            assert c.execute(text("SELECT count(*) FROM orders")).scalar_one() == 2
        command.upgrade(_cfg(url), "head")
    with eng.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == _head()
    eng.dispose()


def test_upgrade_v1_0_0_sqlite_database_to_head(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import sqlite3

    db = tmp_path / "gts_v1.0.0.db"
    con = sqlite3.connect(db)
    con.executescript((FIX / "gts_v1.0.0_sqlite.sql").read_text(encoding="utf-8"))
    con.close()
    _upgrade_and_verify(f"sqlite+pysqlite:///{db.as_posix()}")


@pytest.mark.postgres
def test_upgrade_v1_0_0_postgres_database_to_head() -> None:
    base = os.environ.get("GTS_TEST_PG_URL")
    if not base:
        pytest.skip("GTS_TEST_PG_URL not set")
    import psycopg

    name = "gts_upgrade_v100"
    admin = re.sub(r"^postgresql\+psycopg", "postgresql", base)
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {name}")
    target = base.rsplit("/", 1)[0] + "/" + name
    sql = (FIX / "gts_v1.0.0_postgres.sql").read_text(encoding="utf-8")
    with psycopg.connect(re.sub(r"^postgresql\+psycopg", "postgresql", target), autocommit=True) as c:
        c.execute(sql)  # type: ignore[call-overload]
    try:
        _upgrade_and_verify(target)
    finally:
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
