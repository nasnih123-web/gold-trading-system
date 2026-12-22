def test_live_is_public(client):
    assert client.get("/api/v1/health/live").json() == {"status": "ok"}


def test_protected_requires_token(client):
    assert client.get("/api/v1/market/quotes").status_code == 401
    assert client.get("/api/v1/market/quotes", headers={"X-GTS-Token": "wrong"}).status_code == 401


def test_system_health(db_client, auth):
    r = db_client.get("/api/v1/health/system", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["phase"] == 4
    assert any(x.startswith("LIVE_ADAPTER_NOT_INCLUDED") for x in body["trading"]["reasons"])
    assert body["trading"]["locked"] is True
    names = {c["name"] for c in body["components"]}
    assert {"backend", "database", "mt5_connector", "market_data", "ai_provider"} <= names


def test_quotes_are_tagged_demo(db_client, auth):
    qs = db_client.get("/api/v1/market/quotes", headers=auth).json()
    assert len(qs) == 12  # 8 + XAGUSD, DXY, IR-GOLD24, IR-GERAMI (Increment 2)
    assert all(q["data_quality"] == "DEMO" and q["is_demo"] for q in qs)


def test_instruments_unknown_specs_are_null(client, auth):
    ins = client.get("/api/v1/market/instruments", headers=auth).json()
    assert {i["symbol"] for i in ins} >= {"XAUUSD", "IR-GOLD18", "IR-EMAMI", "IR-QUARTER"}
    assert all(i["contract_size"] is None and i["tick_size"] is None for i in ins)


def test_candles(client, auth):
    r = client.get("/api/v1/market/candles/XAUUSD?timeframe=M15&count=50", headers=auth).json()
    assert r["is_demo"] and len(r["candles"]) == 50
    c = r["candles"][0]
    assert c["l"] <= min(c["o"], c["c"]) and c["h"] >= max(c["o"], c["c"])
    assert client.get("/api/v1/market/candles/NOPE", headers=auth).status_code == 404


def test_orders_are_locked(client, auth):
    r = client.post("/api/v1/trading/orders", headers=auth, json={"symbol": "XAUUSD", "side": "BUY"})
    assert r.status_code == 423
    assert r.json()["error"] == "TRADING_LOCKED"


def test_emergency_acts_on_paper_only(db_client, auth):
    """The old demo-only emergency route is gone; the real one acts on paper state and states it has no live effect."""
    assert db_client.post("/api/v1/trading/emergency/close-all", headers=auth).status_code in (404, 405)
    for a in ("stop-new-trades", "cancel-pending", "close-all", "resume"):
        r = db_client.post(f"/api/v1/execution/emergency/{a}", headers=auth)
        assert r.status_code == 200, r.text
        assert r.json()["live_effect"].startswith("none")


def test_risk_not_prefilled(client, auth):
    r = client.get("/api/v1/trading/risk", headers=auth).json()
    assert r["enabled"] is False and r["risk_per_trade"] is None
