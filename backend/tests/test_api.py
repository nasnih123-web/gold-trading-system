def test_live_is_public(client):
    assert client.get("/api/v1/health/live").json() == {"status": "ok"}


def test_protected_requires_token(client):
    assert client.get("/api/v1/market/quotes").status_code == 401
    assert client.get("/api/v1/market/quotes", headers={"X-GTS-Token": "wrong"}).status_code == 401


def test_system_health(client, auth):
    r = client.get("/api/v1/health/system", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["phase"] == 0
    assert body["trading"]["locked"] is True
    names = {c["name"] for c in body["components"]}
    assert {"backend", "database", "mt5_connector", "market_data", "ai_provider"} <= names


def test_quotes_are_tagged_demo(client, auth):
    qs = client.get("/api/v1/market/quotes", headers=auth).json()
    assert len(qs) == 8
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


def test_emergency_has_no_effect(client, auth):
    for a in ("stop-new-trades", "cancel-pending", "close-all"):
        r = client.post(f"/api/v1/trading/emergency/{a}", headers=auth)
        assert r.status_code == 423 and r.json()["effect"] == "none"


def test_risk_not_prefilled(client, auth):
    r = client.get("/api/v1/trading/risk", headers=auth).json()
    assert r["enabled"] is False and r["risk_per_trade"] is None
