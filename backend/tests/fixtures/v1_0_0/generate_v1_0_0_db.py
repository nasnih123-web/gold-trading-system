"""Build a v1.0.0 database WITH the v1.0.0 code (tag v1.0.0, commit 6972943) for the Increment 10 upgrade test.

Run from a checkout of v1.0.0's backend/:   python gen_v100.py <database-url>
Creates schema with v1.0.0's `alembic upgrade head` (0005_v1_trading_core) and fills it through v1.0.0's own API.
All values are FIXTURE (test quotes, synthetic DEMO dataset), never market data.
"""

from __future__ import annotations

import os
import sys
import tempfile

url = sys.argv[1]
os.environ["GTS_ENV"] = "test"
os.environ["GTS_LOCAL_API_TOKEN"] = "v100-fixture-token"
os.environ["GTS_DATABASE_URL"] = url
os.environ["GTS_SECRET_BACKEND"] = "memory"
os.environ["GTS_DATA_DIR"] = tempfile.mkdtemp()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402

assert app.__version__ == "1.0.0", app.__version__
cfg = Config()
cfg.set_main_option("script_location", os.path.join(os.getcwd(), "alembic"))
cfg.set_main_option("sqlalchemy.url", url)
command.upgrade(cfg, "head")

from app.main import create_app  # noqa: E402

H = {"X-GTS-Token": "v100-fixture-token"}
c = TestClient(create_app())


def ok(r):  # type: ignore[no-untyped-def]
    assert r.status_code < 300, (r.request.method, r.request.url, r.status_code, r.text[:400])
    return r.json()


SPEC = {"account_currency": "USD", "contract_size": "100", "tick_size": "0.01", "tick_value": "1", "min_volume": "0.01",
        "volume_step": "0.01", "max_volume": "50", "leverage": "100", "confirm_verified": True, "source": "FIXTURE spec (v1.0.0 upgrade test)"}
ok(c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC, headers=H))
ok(c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2650.0", "ask": "2650.3", "source": "FIXTURE quote"}, headers=H))
acc = ok(c.post("/api/v1/accounts", json={"alias": "Paper v1", "account_type": "PAPER", "currency": "USD", "initial_balance": "10000"},
                headers=H))
ok(c.put("/api/v1/trading/risk/draft", json={"risk_per_trade": "1", "maximum_positions": 3, "daily_loss_limit": "3",
                                             "weekly_loss_limit": "6", "maximum_drawdown": "15"
                                             }, headers=H))
ok(c.post("/api/v1/trading/risk/confirm", json={"confirm": True, "phrase": "I CONFIRM THESE RISK LIMITS"}, headers=H))
o1 = ok(c.post("/api/v1/execution/orders", json={"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1",
                                                  "stop_loss": "2645", "take_profit": "2670", "idempotency_key": "v100-order-1"}, headers=H))
o2 = ok(c.post("/api/v1/execution/orders", json={"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1",
                                                  "stop_loss": "2645", "take_profit": "2670", "idempotency_key": "v100-order-2"}, headers=H))
pos = ok(c.get(f"/api/v1/execution/positions?account_id={acc['id']}", headers=H))
ok(c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2655.0", "ask": "2655.3", "source": "FIXTURE quote"}, headers=H))
ok(c.post(f"/api/v1/execution/positions/{pos[0]['id']}/close", headers=H))  # one closed (realized P&L), one stays open
strategies = ok(c.get("/api/v1/strategies", headers=H))
ema = next(s for s in strategies if s["name"] == "EMA Trend Cross")
ok(c.post(f"/api/v1/strategies/{ema['id']}/versions", json={"definition": ema["definition"], "source_type": "VISUAL"}, headers=H))
ds = ok(c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": "H1", "bars": 600}, headers=H))
vid = next(s for s in ok(c.get("/api/v1/strategies", headers=H)) if s["name"] == "RSI Mean Reversion")["version_id"]
bt = ok(c.post("/api/v1/backtests", json={"strategy_version_id": vid, "symbol": "XAUUSD", "timeframe": "H1",
                                         "data_source": "DATASET", "dataset_id": ds["id"], "contract_size": "100", "spread": "0.3",
                                         "monte_carlo_runs": 50}, headers=H))
print("v1.0.0 fixture built:", {"account": acc["id"], "orders": [o1["order"]["status"], o2["order"]["status"]], "dataset": ds["id"],
                                "dataset_sha256": ds["data_sha256"], "backtest": bt["id"],
                                "result_sha256": bt["reproducibility"]["result_sha256"]})
