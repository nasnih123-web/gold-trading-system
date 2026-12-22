"""Increment 9: migration 0012 with existing data (SQLite file + PostgreSQL in CI) - orders.user_id backfill, per-user
idempotency uniqueness (#43), append-only audit_logs triggers, downgrade."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cfg(url: str) -> Config:
    c = Config()  # no ini file: env.py would otherwise reconfigure (and disable) the test loggers
    c.set_main_option("script_location", os.path.join(ROOT, "alembic"))
    c.set_main_option("sqlalchemy.url", url)
    return c


def _dummy(col: sa.Column) -> object:
    t = col.type
    if isinstance(t, sa.Uuid) or col.name == "id" or col.name.endswith("_id"):
        return uuid.uuid4()
    if isinstance(t, sa.DateTime):
        return datetime.now(UTC)
    if isinstance(t, sa.Boolean):
        return False
    if isinstance(t, sa.Integer):
        return 0
    if isinstance(t, sa.Numeric):
        return Decimal("1")
    if isinstance(t, sa.JSON):
        return {}
    return "x"


def _insert(conn, md: sa.MetaData, table: str, **values: object) -> None:  # type: ignore[no-untyped-def]
    t = md.tables[table]
    row = {c.name: _dummy(c) for c in t.columns if not c.nullable and c.server_default is None}
    row.update(values)
    if conn.dialect.name == "sqlite":  # reflected SQLite UUID columns are CHAR(32) hex
        row = {k: (v.hex if isinstance(v, uuid.UUID) else v) for k, v in row.items()}
    conn.execute(t.insert().values(**row))


def _exercise(url: str) -> None:
    from app.core.config import get_settings

    old = os.environ.get("GTS_DATABASE_URL")
    os.environ["GTS_DATABASE_URL"] = url  # alembic/env.py takes the URL from the settings
    get_settings.cache_clear()
    try:
        _run(url)
    finally:
        if old is None:
            os.environ.pop("GTS_DATABASE_URL", None)
        else:
            os.environ["GTS_DATABASE_URL"] = old
        get_settings.cache_clear()


def _run(url: str) -> None:
    cfg = _cfg(url)
    eng0 = create_engine(url)
    if eng0.dialect.name == "postgresql":  # rows left by other tests could block the downgrade of 0012
        tables = [t for t in sa.inspect(eng0).get_table_names() if t != "alembic_version"]
        if tables:
            with eng0.begin() as c:
                c.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " CASCADE"))
    eng0.dispose()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "0011_live_readiness")
    eng = create_engine(url)
    md = sa.MetaData()
    md.reflect(eng)
    u1, u2, a1, a2, inst = (uuid.uuid4() for _ in range(5))
    with eng.begin() as c:
        _insert(c, md, "users", id=u1, email="a@example.com")
        _insert(c, md, "users", id=u2, email="b@example.com")
        _insert(c, md, "instruments", id=inst, symbol="XAUUSD")
        _insert(c, md, "trading_accounts", id=a1, user_id=u1)
        _insert(c, md, "trading_accounts", id=a2, user_id=u2)
        _insert(c, md, "orders", account_id=a1, instrument_id=inst, idempotency_key="k-1", side="BUY", order_type="MARKET",
                status="FILLED", volume=Decimal("0.1"), mode="PAPER")
        _insert(c, md, "audit_logs", id=uuid.uuid4(), category="SECURITY", action="before-0012", occurred_at=datetime.now(UTC))
    command.upgrade(cfg, "head")
    md2 = sa.MetaData()
    md2.reflect(eng)
    with eng.begin() as c:
        assert c.execute(text("SELECT user_id FROM orders")).scalar() in (u1, u1.hex, str(u1))
        # the same key is now allowed for another user ...
        _insert(c, md2, "orders", account_id=a2, user_id=u2, instrument_id=inst, idempotency_key="k-1", side="BUY",
                order_type="MARKET", status="FILLED", volume=Decimal("0.1"), mode="PAPER")
    with pytest.raises(sa.exc.IntegrityError), eng.begin() as c:  # ... but never twice for one user
        _insert(c, md2, "orders", account_id=a1, user_id=u1, instrument_id=inst, idempotency_key="k-1", side="BUY",
                order_type="MARKET", status="FILLED", volume=Decimal("0.1"), mode="PAPER")
    for stmt in ("UPDATE audit_logs SET action = 'tampered'", "DELETE FROM audit_logs"):
        with pytest.raises(sa.exc.DBAPIError) as e, eng.begin() as c:
            c.execute(text(stmt))
        assert "append-only" in str(e.value)
    with eng.begin() as c:
        _insert(c, md2, "audit_logs", id=uuid.uuid4(), category="SECURITY", action="after-0012", occurred_at=datetime.now(UTC))
        assert c.execute(text("SELECT count(*) FROM audit_logs")).scalar() == 2
    # Review N4: with a per-user duplicate key the downgrade refuses up front with a clear message and keeps every row
    with pytest.raises(RuntimeError, match="Cannot downgrade 0012_cloud_security: 1 idempotency key"):
        command.downgrade(cfg, "0011_live_readiness")
    with eng.begin() as c:
        assert c.execute(text("SELECT count(*) FROM orders")).scalar() == 2
        ver = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert ver in ("0012_cloud_security", "0013_user_secrets")  # SQLite has no transactional DDL: 0013 may be down
        uqs = {u["name"] for u in sa.inspect(c).get_unique_constraints("orders")}
        assert "uq_orders_user_idempotency_key" in uqs and "uq_orders_idempotency_key" not in uqs  # 0012 left intact
    with eng.begin() as c:  # downgrade needs the per-user duplicate gone (it restores the global unique key)
        c.execute(text("DELETE FROM orders WHERE account_id = :a"), {"a": a2 if eng.dialect.name == "postgresql" else a2.hex})
    command.downgrade(cfg, "0011_live_readiness")
    command.upgrade(cfg, "head")
    eng.dispose()


def test_migration_0012_sqlite_with_data(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _exercise(f"sqlite+pysqlite:///{(tmp_path / 'm.db').as_posix()}")


@pytest.mark.postgres
def test_migration_0012_postgres_with_data() -> None:
    url = os.environ.get("GTS_TEST_PG_URL")
    if not url:
        pytest.skip("GTS_TEST_PG_URL not set")
    _exercise(url)  # ends at head, so the other PostgreSQL tests still find the full schema
