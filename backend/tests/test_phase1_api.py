from tests.conftest import TOKEN

H = {"X-GTS-Token": TOKEN}


def test_strategies_seed_crud_and_versions(db_client) -> None:  # type: ignore[no-untyped-def]
    r = db_client.get("/api/v1/strategies", headers=H)
    assert r.status_code == 200
    names = {s["name"] for s in r.json()}
    assert {"EMA Trend Cross", "RSI Mean Reversion", "Donchian Breakout"} <= names
    body = {
        "name": "My rule",
        "definition": {
            "entry_long": {"all": [{"op": "gt", "left": "close", "right": 1}]},
            "stop_loss": {"type": "percent", "value": 0.5},
        },
    }
    c = db_client.post("/api/v1/strategies", json=body, headers=H)
    assert c.status_code == 201 and c.json()["version"] == 1
    sid = c.json()["id"]
    v2 = db_client.post(f"/api/v1/strategies/{sid}/versions", json={"definition": body["definition"]}, headers=H)
    assert v2.json()["version"] == 2
    assert len(db_client.get(f"/api/v1/strategies/{sid}", headers=H).json()["versions"]) == 2
    assert db_client.post(f"/api/v1/strategies/{sid}/archive", headers=H).json()["archived"] is True
    assert sid not in {s["id"] for s in db_client.get("/api/v1/strategies", headers=H).json()}


def test_invalid_definition_rejected(db_client) -> None:  # type: ignore[no-untyped-def]
    bad = {
        "name": "x",
        "definition": {
            "entry_long": {"all": [{"op": "gt", "left": "evil()", "right": 1}]},
            "stop_loss": {"type": "points", "value": 1},
        },
    }
    assert db_client.post("/api/v1/strategies", json=bad, headers=H).status_code == 422
    v = db_client.post("/api/v1/strategies/validate", json=bad["definition"], headers=H).json()
    assert v["valid"] is False and v["errors"]


def test_backtest_demo_is_labelled_and_saved(db_client) -> None:  # type: ignore[no-untyped-def]
    strategies = db_client.get("/api/v1/strategies", headers=H).json()
    vid = strategies[0]["version_id"]
    r = db_client.post(
        "/api/v1/backtests",
        headers=H,
        json={
            "strategy_version_id": vid,
            "symbol": "XAUUSD",
            "timeframe": "H1",
            "bars": 1500,
            "contract_size": "100",
            "spread": "0.3",
            "commission_per_lot": "3.5",
        },
    )
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["is_demo"] is True and j["data_source"] == "DEMO"
    assert "DEMO" in j["warnings"][0]
    assert len(j["equity_curve"]) == 1500
    hist = db_client.get("/api/v1/backtests", headers=H).json()
    assert hist[0]["id"] == j["id"]
    assert next(s for s in db_client.get("/api/v1/strategies", headers=H).json() if s["version_id"] == vid)["backtest_runs"] == 1


def test_backtest_requires_contract_size_and_valid_csv(db_client) -> None:  # type: ignore[no-untyped-def]
    d = {"entry_long": {"all": [{"op": "gt", "left": "close", "right": 1}]}, "stop_loss": {"type": "points", "value": 1}}
    assert db_client.post("/api/v1/backtests", headers=H, json={"definition": d}).status_code == 422
    r = db_client.post(
        "/api/v1/backtests", headers=H, json={"definition": d, "contract_size": "1", "data_source": "CSV", "csv": "a,b\n1,2\n"}
    )
    assert r.status_code == 422 and "CSV" in r.json()["detail"]


def test_risk_draft_never_enables_trading(db_client) -> None:  # type: ignore[no-untyped-def]
    assert db_client.get("/api/v1/trading/risk", headers=H).json()["status"] == "NOT_CONFIGURED"
    r = db_client.put("/api/v1/trading/risk/draft", headers=H, json={"risk_per_trade": "1", "daily_loss_limit": "3"})
    j = r.json()
    assert j["status"] == "DRAFT" and j["enabled"] is False and j["confirmed_by_owner_at"] is None
    assert j["risk_per_trade"] == "1"
    assert db_client.put("/api/v1/trading/risk/draft", headers=H, json={"risk_per_trade": "150"}).status_code == 422
    assert db_client.post("/api/v1/trading/orders", headers=H, json={}).status_code == 423


def test_new_routes_require_token(db_client) -> None:  # type: ignore[no-untyped-def]
    for path in ("/api/v1/strategies", "/api/v1/backtests"):
        assert db_client.get(path).status_code == 401


def test_walk_forward_endpoint(db_client) -> None:  # type: ignore[no-untyped-def]
    c, h = db_client, H
    sv = next(r["version_id"] for r in c.get("/api/v1/strategies", headers=h).json() if r["name"] == "EMA Trend Cross")
    body = {
        "strategy_version_id": sv,
        "data_source": "DEMO",
        "bars": 2000,
        "contract_size": "100",
        "initial_capital": "5000",
        "grid": {"indicators.fast.period": [10, 20]},
        "folds": 3,
        "min_trades": 3,
    }
    r = c.post("/api/v1/backtests/walk-forward", json=body, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["is_demo"] is True and len(r.json()["folds"]) == 3
    bad = c.post("/api/v1/backtests/walk-forward", json=body | {"grid": {"x.y": [1]}}, headers=h)
    assert bad.status_code == 422


SPEC = {
    "account_currency": "USD",
    "contract_size": "100",
    "tick_size": "0.01",
    "tick_value": "1",
    "min_volume": "0.01",
    "volume_step": "0.01",
    "max_volume": "50",
    "leverage": "100",
    "spread": "0.3",
    "commission_per_lot_side": "3.5",
}


def test_contract_spec_verification_rules_and_audit(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    empty = c.get("/api/v1/instruments/XAUUSD/spec", headers=H).json()
    assert empty["exists"] is False and empty["verification"] == "UNVERIFIED" and "tick_value" in empty["missing_for_sizing"]
    assert c.put("/api/v1/instruments/NOPE/spec", json=SPEC, headers=H).status_code == 404
    # verification needs a source
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC | {"confirm_verified": True}, headers=H).status_code == 422
    # verification needs margin info
    no_lev = {k: v for k, v in SPEC.items() if k != "leverage"}
    r = c.put("/api/v1/instruments/XAUUSD/spec", json=no_lev | {"confirm_verified": True, "source": "MT5 spec"}, headers=H)
    assert r.status_code == 422
    ok = c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC | {"confirm_verified": True, "source": "MT5 spec"}, headers=H).json()
    assert ok["verification"] == "USER_VERIFIED" and ok["verified_at"]
    # any later save without re-confirming drops back to UNVERIFIED
    again = c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC | {"spread": "0.4"}, headers=H).json()
    assert again["verification"] == "UNVERIFIED" and again["spread"].startswith("0.4")
    listed = {s["symbol"]: s for s in c.get("/api/v1/instruments/specs", headers=H).json()}
    assert listed["XAUUSD"]["exists"] and not listed["IR-EMAMI"]["exists"]


def test_position_size_endpoint(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    body = {"equity": "10000", "entry": "2650", "stop": "2640", "risk_pct": "1"}
    r = c.post("/api/v1/instruments/XAUUSD/position-size", json=body, headers=H).json()
    assert r["status"] == "INCOMPLETE_SPEC" and r["volume"] is None and r["verification"] == "UNVERIFIED"
    c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC, headers=H)
    r = c.post("/api/v1/instruments/XAUUSD/position-size", json=body, headers=H).json()
    assert r["status"] == "OK" and r["volume"] == "0.09" and r["verification"] == "UNVERIFIED"
    small = c.post("/api/v1/instruments/XAUUSD/position-size", json=body | {"equity": "500"}, headers=H).json()
    assert small["status"] == "BELOW_MIN_VOLUME" and small["volume"] is None


def test_backtest_with_saved_spec(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    sv = next(r["version_id"] for r in c.get("/api/v1/strategies", headers=H).json() if r["name"] == "EMA Trend Cross")
    body = {"strategy_version_id": sv, "bars": 1200, "use_saved_spec": True, "save": False, "initial_capital": "10000"}
    assert c.post("/api/v1/backtests", json=body, headers=H).status_code == 422  # no saved spec yet
    assert c.post("/api/v1/backtests", json=body | {"use_saved_spec": False}, headers=H).status_code == 422  # no contract size
    c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC | {"confirm_verified": True, "source": "MT5 spec"}, headers=H)
    resp = c.post("/api/v1/backtests", json=body | {"sizing": "risk"}, headers=H)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert r["contract_spec"] == {"source": "saved", "profile": "default", "verification": "USER_VERIFIED", "unit": "LOT"}
    assert not any("UNVERIFIED" in w for w in r["warnings"]) and any("USER_VERIFIED" in w for w in r["warnings"])
    inline = c.post("/api/v1/backtests", json=body | {"use_saved_spec": False, "contract_size": "100"}, headers=H).json()
    assert inline["contract_spec"]["verification"] == "UNVERIFIED" and any("UNVERIFIED" in w for w in inline["warnings"])
