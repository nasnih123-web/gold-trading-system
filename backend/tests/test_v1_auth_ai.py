"""Phase 4 local multi-user auth; AI gateway (fallback, breaker, keys never returned); Telegram; static safety."""

import pathlib

import httpx
import pytest

from app.core.config import get_settings
from app.modules.ai import gateway as G
from app.modules.notifications.telegram import TelegramError, send_message
from tests.test_phase1_api import H


@pytest.fixture
def users_mode(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("GTS_AUTH_MODE", "users")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_users_mode_login_roles_logout(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    assert c.get("/api/v1/auth/status").json() == {"mode": "users", "login_required": True}
    assert c.get("/api/v1/strategies").status_code == 401
    # the owner (local token) creates a read-only user
    r = c.post("/api/v1/auth/users", json={"email": "viewer@example.com", "display_name": "V", "password": "correct horse battery",
                                          "role": "viewer"}, headers=H)
    assert r.status_code == 201 and r.json()["has_password"] is True
    assert c.post("/api/v1/auth/login", json={"email": "viewer@example.com", "password": "wrong password!"}).status_code == 401
    tok = c.post("/api/v1/auth/login", json={"email": "viewer@example.com", "password": "correct horse battery"}).json()["token"]
    bearer = {"Authorization": f"Bearer {tok}"}
    assert c.get("/api/v1/auth/me", headers=bearer).json()["role"] == "viewer"
    assert c.get("/api/v1/strategies", headers=bearer).status_code == 200
    assert c.post("/api/v1/accounts", json={"alias": "x", "account_type": "PAPER", "currency": "USD"}, headers=bearer).status_code == 403
    assert c.get("/api/v1/auth/users", headers=bearer).status_code == 403
    c.post("/api/v1/auth/logout", headers=bearer)
    assert c.get("/api/v1/strategies", headers=bearer).status_code == 401


def test_login_rate_limited(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    for _ in range(5):
        db_client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "x"})
    assert db_client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "x"}).status_code == 429


def test_users_are_isolated(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    c.post("/api/v1/auth/users", json={"email": "a@example.com", "display_name": "A", "password": "a-long-password", "role": "admin"},
           headers=H)
    tok = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "a-long-password"}).json()["token"]
    c.post("/api/v1/accounts", json={"alias": "owner acct", "account_type": "PAPER", "currency": "USD"}, headers=H)
    assert c.get("/api/v1/accounts", headers={"Authorization": f"Bearer {tok}"}).json() == []


def test_password_hashing() -> None:
    from app.core.security import hash_password, hash_password_pbkdf2, verify_password

    h = hash_password_pbkdf2("s3cret-pass", iterations=1000)  # legacy v1.0.0 format still verifies (Increment 9)
    assert h.startswith("pbkdf2_sha256$1000$") and verify_password("s3cret-pass", h) and not verify_password("nope", h)
    a = hash_password("s3cret-pass")  # new hashes are Argon2id
    assert a.startswith("$argon2id$") and verify_password("s3cret-pass", a) and not verify_password("nope", a)


def _transport(responses: list[httpx.Response], seen: list[httpx.Request]) -> httpx.MockTransport:
    it = iter(responses)

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return next(it)

    return httpx.MockTransport(handler)


def _ok(text: str = "hello") -> httpx.Response:
    return httpx.Response(200, json={"model": "m", "choices": [{"message": {"content": text}}],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 2}})


def test_gateway_retry_fallback_and_breaker(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    G._breakers.clear()
    seen: list[httpx.Request] = []
    tr = _transport([httpx.Response(500), httpx.Response(502), httpx.Response(503), _ok("from groq")], seen)
    res = G.complete([{"role": "user", "content": "hi"}], [("openrouter", "m1", "k1"), ("groq", "m2", "k2")], transport=tr)
    assert res.provider == "groq" and res.content == "from groq" and res.attempts[0]["status"] == "ERROR"
    assert seen[0].headers["authorization"] == "Bearer k1" and seen[0].url.host == "openrouter.ai"
    assert seen[-1].url.host == "api.groq.com"
    assert "never place" in seen[0].content.decode()  # system prompt guards the role
    with pytest.raises(G.AIError) as e:
        G.complete([{"role": "user", "content": "x"}], [], transport=tr)
    assert e.value.status == "NOT_CONFIGURED"
    b = G.Breaker(threshold=2)
    b.record(False)
    b.record(False)
    assert b.allow() is False


def test_ai_api_not_configured_and_secrets_write_only(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    r = c.post("/api/v1/ai/chat", json={"messages": [{"role": "user", "content": "salam"}]}, headers=H)
    assert r.status_code == 409 and "NOT_CONFIGURED" in r.text
    assert c.put("/api/v1/settings/secrets/groq_api_key", json={"value": "gsk_test_value_123"}, headers=H).json()["configured"] is True
    allset = c.get("/api/v1/settings", headers=H).json()
    assert allset["secrets"]["groq_api_key"] is True and "gsk_test_value_123" not in str(allset)
    st = c.get("/api/v1/ai/status", headers=H).json()
    assert next(p for p in st["providers"] if p["name"] == "groq")["configured"] is True
    assert c.put("/api/v1/settings/secrets/not_a_secret", json={"value": "xxxxxx"}, headers=H).status_code == 404
    c.delete("/api/v1/settings/secrets/groq_api_key", headers=H)
    assert c.get("/api/v1/settings", headers=H).json()["secrets"]["groq_api_key"] is False
    cons = {x["name"]: x for x in c.get("/api/v1/settings/connectors", headers=H).json()}
    assert cons["none"]["status"] == "NOT_CONFIGURED" and cons["telegram"]["status"] == "NOT_CONFIGURED"
    assert c.post("/api/v1/settings/telegram/test", headers=H).status_code == 409


def test_telegram_send_and_error_hides_token() -> None:
    seen: list[httpx.Request] = []
    send_message("123:ABC", "42", "hi", transport=_transport([_ok()], seen))
    assert seen[0].url.path == "/bot123:ABC/sendMessage"
    with pytest.raises(TelegramError) as e:
        send_message("123:SECRET", "42", "hi", transport=_transport([httpx.Response(401)], []))
    assert "SECRET" not in str(e.value)
    with pytest.raises(TelegramError):
        send_message("", "42", "hi")


def test_no_live_order_routing_code_anywhere() -> None:
    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    for p in root.rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert "order_send" not in src, p
        assert "import MetaTrader5" not in src, p
    mt5 = (root / "modules" / "connectors" / "mt5.py").read_text(encoding="utf-8")
    for forbidden in ("order_check", "order_calc", ".positions_close", "TRADE_ACTION"):
        assert forbidden not in mt5


def test_audit_endpoint_lists_actions(db_client) -> None:  # type: ignore[no-untyped-def]
    db_client.put("/api/v1/settings/secrets/groq_api_key", json={"value": "gsk_audit_test"}, headers=H)
    rows = db_client.get("/api/v1/audit", headers=H).json()
    assert rows[0]["action"] == "secret.set" and "gsk_audit_test" not in str(rows)
