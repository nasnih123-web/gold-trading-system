from decimal import Decimal as D

from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.database.base import Base
from app.modules.analytics import metrics as m


def test_metrics():
    p = [D(10), D(-5), D(20), D(-5)]
    assert m.win_rate(p) == D("0.5")
    assert m.profit_factor(p) == D(3)
    assert m.expectancy(p) == D(5)
    assert m.max_drawdown([D(100), D(120), D(90), D(130)]) == D("0.25")
    assert m.win_rate([]) is None and m.profit_factor([D(1)]) is None
    assert m.sharpe_ratio([0.01]) is None


def test_schema_creates_all_tables():
    eng = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(eng)
    tables = set(inspect(eng).get_table_names())
    assert {
        "users",
        "instruments",
        "market_ticks",
        "trading_accounts",
        "strategies",
        "strategy_versions",
        "trading_signals",
        "orders",
        "risk_configurations",
        "audit_logs",
    } <= tables


def test_protocols_importable():
    import importlib

    for mod in [
        "market_data",
        "instruments",
        "strategies",
        "strategy_builder",
        "backtesting",
        "optimization",
        "execution",
        "risk_management",
        "portfolio",
        "ai",
        "news",
        "notifications",
        "analytics",
        "audit",
    ]:
        importlib.import_module(f"app.modules.{mod}.interfaces")
