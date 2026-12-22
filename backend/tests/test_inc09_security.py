"""Increment 9: authentication hardening, sessions, MFA, rate limiting, cloud-mode rules, security headers, log
redaction, append-only audit (API surface), RBAC on every route, tenant isolation and per-user idempotency (#43)."""

from __future__ import annotations

import logging
from datetime import timedelta
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from app.core import mfa
from app.core import secrets as S
from app.core.config import Settings, get_settings
from app.core.logging import redact
from app.core.ratelimit import DatabaseRateLimiter, MemoryRateLimiter, reset_memory
from app.core.security import hash_password, hash_password_pbkdf2, needs_rehash, require_admin, require_local_token, verify_password
from app.database.base import utcnow
from app.main import create_app
from app.models import AuditLog, User, UserSession
from tests.test_inc01_risk_engine import FULL
from tests.test_phase1_api import H

PW = "correct horse battery"


@pytest.fixture
def users_mode(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("GTS_AUTH_MODE", "users")
    get_settings.cache_clear()
    reset_memory()
    yield monkeypatch
    get_settings.cache_clear()
    reset_memory()


def _mk(c, email: str, role: str = "admin", pw: str = PW) -> None:  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/auth/users", json={"email": email, "display_name": email[:3], "password": pw, "role": role}, headers=H)
    assert r.status_code == 201, r.text


def _login(c, email: str, pw: str = PW, **kw) -> dict:  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/auth/login", json={"email": email, "password": pw} | kw)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _db(c):  # type: ignore[no-untyped-def]
    return sessionmaker(bind=c.engine, expire_on_commit=False)()


# ---------------------------------------------------------------------------------------------- passwords
def test_argon2id_and_legacy_pbkdf2() -> None:
    h = hash_password(PW)
    assert h.startswith("$argon2id$") and verify_password(PW, h) and not verify_password("nope", h) and not needs_rehash(h)
    legacy = hash_password_pbkdf2(PW, iterations=1000)
    assert verify_password(PW, legacy) and needs_rehash(legacy)
    assert not verify_password(PW, None) and not verify_password(PW, "garbage")


def test_login_rehashes_legacy_pbkdf2(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "old@example.com")
    with _db(c) as s:
        s.execute(update(User).where(User.email == "old@example.com").values(password_hash=hash_password_pbkdf2(PW, 1000)))
        s.commit()
    _login(c, "old@example.com")
    with _db(c) as s:
        u = s.scalar(select(User).where(User.email == "old@example.com"))
        assert u.password_hash.startswith("$argon2id$")
        assert s.scalar(select(AuditLog).where(AuditLog.action == "auth.password_rehashed")) is not None


# ---------------------------------------------------------------------------------------------- sessions
def test_session_rotation_listing_revocation_and_expiry(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    b1 = _login(c, "a@example.com")
    b2 = _login(c, "a@example.com")
    rows = c.get("/api/v1/auth/sessions", headers=b1).json()
    assert len(rows) == 2 and sum(r["current"] for r in rows) == 1 and all(r["state"] == "ACTIVE" for r in rows)
    # rotation: the old token stops working at once
    new = c.post("/api/v1/auth/refresh", headers=b1).json()["token"]
    assert c.get("/api/v1/auth/me", headers=b1).status_code == 401
    b1 = {"Authorization": f"Bearer {new}"}
    assert c.get("/api/v1/auth/me", headers=b1).status_code == 200
    # revoke the other device, then sign out
    assert c.post("/api/v1/auth/sessions/revoke-others", headers=b1).json()["revoked"] == 1
    assert c.get("/api/v1/auth/me", headers=b2).status_code == 401
    b3 = _login(c, "a@example.com")
    sid = next(r["id"] for r in c.get("/api/v1/auth/sessions", headers=b3).json() if r["current"])
    assert c.delete(f"/api/v1/auth/sessions/{sid}", headers=b1).json()["revoked"] is True
    assert c.get("/api/v1/auth/me", headers=b3).status_code == 401
    # idle and absolute expiry
    with _db(c) as s:
        s.execute(update(UserSession).where(UserSession.revoked_at.is_(None)).values(last_seen_at=utcnow() - timedelta(hours=2)))
        s.commit()
    assert c.get("/api/v1/auth/me", headers=b1).status_code == 401
    b4 = _login(c, "a@example.com")
    with _db(c) as s:
        s.execute(update(UserSession).where(UserSession.revoked_at.is_(None)).values(expires_at=utcnow() - timedelta(seconds=1)))
        s.commit()
    assert c.get("/api/v1/auth/me", headers=b4).status_code == 401


def test_password_change_and_admin_actions_revoke_sessions(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    _mk(c, "v@example.com", role="viewer")
    keep, other = _login(c, "a@example.com"), _login(c, "a@example.com")
    assert c.post("/api/v1/auth/password", json={"current_password": "wrong-password", "new_password": "another long pw"},
                  headers=keep).status_code == 403
    r = c.post("/api/v1/auth/password", json={"current_password": PW, "new_password": "another long pw"}, headers=keep)
    assert r.status_code == 200 and r.json()["other_sessions_revoked"] == 1
    assert c.get("/api/v1/auth/me", headers=other).status_code == 401
    assert c.get("/api/v1/auth/me", headers=keep).status_code == 200
    _login(c, "a@example.com", "another long pw")
    # a viewer can change its own password (self-service) but nothing else
    vb = _login(c, "v@example.com")
    assert c.post("/api/v1/auth/password", json={"current_password": PW, "new_password": "viewer new pw!"}, headers=vb).status_code == 200
    # deactivation, role change and password reset by an admin revoke every session of that user
    uid = next(u["id"] for u in c.get("/api/v1/auth/users", headers=H).json() if u["email"] == "v@example.com")
    for patch, current_pw in (({"role": "admin"}, "viewer new pw!"), ({"password": "reset by admin 1"}, "viewer new pw!"),
                              ({"is_active": False}, "reset by admin 1")):
        vb = _login(c, "v@example.com", current_pw)
        r = c.put(f"/api/v1/auth/users/{uid}", json=patch, headers=H)
        assert r.status_code == 200 and r.json()["sessions_revoked"] >= 1, (patch, r.text)
        assert c.get("/api/v1/auth/me", headers=vb).status_code == 401
    assert c.post("/api/v1/auth/login", json={"email": "v@example.com", "password": "reset by admin 1"}).status_code == 401


def test_admin_can_list_and_revoke_another_users_sessions(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    b = _login(c, "a@example.com")
    uid = next(u["id"] for u in c.get("/api/v1/auth/users", headers=H).json() if u["email"] == "a@example.com")
    assert len(c.get(f"/api/v1/auth/users/{uid}/sessions", headers=H).json()) == 1
    assert c.post(f"/api/v1/auth/users/{uid}/revoke-sessions", headers=H).json()["revoked"] == 1
    assert c.get("/api/v1/auth/me", headers=b).status_code == 401


# ---------------------------------------------------------------------------------------------- brute force / rate limit
def test_account_lockout_and_ip_limit(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    for _ in range(5):
        assert c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong-password"}).status_code == 401
    assert c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 429  # even the right one
    users_mode.setenv("GTS_LOGIN_MAX_ATTEMPTS_PER_IP", "3")
    get_settings.cache_clear()
    reset_memory()
    codes = [c.post("/api/v1/auth/login", json={"email": f"x{i}@example.com", "password": "whatever"}).status_code for i in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    with _db(c) as s:
        assert s.scalar(select(AuditLog).where(AuditLog.action == "auth.login_rate_limited")) is not None


def test_memory_limiter_is_bounded() -> None:
    m = MemoryRateLimiter(max_keys=100)
    for i in range(10_000):
        m.hit(f"ip:{i}", 300)
    assert len(m) == 100 and m.count("ip:9999", 300) == 1 and m.count("ip:0", 300) == 0


def test_database_limiter_is_shared_between_workers(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    with _db(c) as w1, _db(c) as w2:  # two sessions = two workers sharing the database
        a, b = DatabaseRateLimiter(w1), DatabaseRateLimiter(w2)
        assert a.hit("acct:x", 300) == 1 and b.hit("acct:x", 300) == 2 and a.count("acct:x", 300) == 2
        b.reset("acct:x")
        assert a.count("acct:x", 300) == 0
    users_mode.setenv("GTS_RATE_LIMIT_BACKEND", "database")
    get_settings.cache_clear()
    _mk(c, "a@example.com")
    for _ in range(5):
        c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    assert c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 429


# ---------------------------------------------------------------------------------------------- MFA
def test_totp_rfc6238_vector() -> None:
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # gitleaks:allow - public RFC 6238 appendix B test seed "12345678901234567890"
    assert mfa.code_at(secret, 59 // 30) == "287082"
    assert mfa.code_at(secret, 1111111109 // 30) == "081804"
    step = mfa.verify(secret, "287082", None, now=59)
    assert step == 1 and mfa.verify(secret, "287082", step, now=59) is None  # replay refused


def test_mfa_enrol_login_replay_and_disable(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    b = _login(c, "a@example.com")
    r = c.post("/api/v1/auth/mfa/setup", headers=b)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "MFA_KEY_NOT_CONFIGURED"
    users_mode.setenv("GTS_DATA_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    r = c.post("/api/v1/auth/mfa/setup", headers=b).json()
    secret = r["secret"]
    assert r["otpauth_uri"].startswith("otpauth://totp/") and r["enabled"] is False
    with _db(c) as s:
        enc = s.scalar(select(User.totp_secret_enc).where(User.email == "a@example.com"))
        assert enc and secret not in enc  # encrypted at rest
    now_step = mfa.current_step()
    assert c.post("/api/v1/auth/mfa/enable", json={"code": "000000" if mfa.code_at(secret, now_step) != "000000" else "111111"},
                  headers=b).status_code == 422
    assert c.post("/api/v1/auth/mfa/enable", json={"code": mfa.code_at(secret, now_step)}, headers=b).json()["enabled"] is True
    r = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "MFA_REQUIRED"
    r = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW, "totp": mfa.code_at(secret, now_step)})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "MFA_INVALID"  # step already used to enable
    nxt = mfa.code_at(secret, now_step + 1)
    b2 = _login(c, "a@example.com", totp=nxt)
    assert c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": PW, "totp": nxt}).status_code == 401  # replay
    assert any(x["mfa"] for x in c.get("/api/v1/auth/sessions", headers=b2).json())
    assert c.post("/api/v1/auth/mfa/disable", json={"password": "bad", "code": "123456"}, headers=b2).status_code == 403
    users_mode.setattr(mfa, "current_step", lambda now=None: now_step + 2)
    r = c.post("/api/v1/auth/mfa/disable", json={"password": PW, "code": mfa.code_at(secret, now_step + 2)}, headers=b2)
    assert r.json()["enabled"] is False


# ---------------------------------------------------------------------------------------------- cloud mode
def test_cloud_settings_validation() -> None:
    ok = {"deployment_mode": "cloud", "api_host": "0.0.0.0", "auth_mode": "users", "cors_origins": ["https://gts.example.com"]}  # noqa: S104
    Settings(**ok)
    for bad in ({"auth_mode": "token"}, {"cors_origins": ["*"]}, {"cors_origins": ["http://gts.example.com"]},
                {"cors_origins": ["https://localhost:5173"]}, {"env": "production", "rate_limit_backend": "memory"}):
        with pytest.raises(ValidationError):
            Settings(**(ok | bad))
    Settings(**(ok | {"env": "production", "rate_limit_backend": "database"}))


def test_cloud_production_refuses_tls_off(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Review N3: GTS_REQUIRE_TLS=false must not be accepted in cloud production (only in cloud dev/test behind a lab proxy)."""
    ok = {"deployment_mode": "cloud", "api_host": "0.0.0.0", "auth_mode": "users", "cors_origins": ["https://gts.example.com"],  # noqa: S104
          "env": "production", "rate_limit_backend": "database"}
    with pytest.raises(ValidationError, match="TLS"):
        Settings(**(ok | {"require_tls": False}))
    monkeypatch.setenv("GTS_REQUIRE_TLS", "false")
    with pytest.raises(ValidationError, match="TLS"):
        Settings(**ok)
    assert Settings(**(ok | {"env": "test"})).require_tls is False  # non-production cloud may still opt out
    monkeypatch.delenv("GTS_REQUIRE_TLS")
    assert Settings(**ok).require_tls is True
    assert Settings(require_tls=False).require_tls is False  # local desktop mode: the setting has no effect there


@pytest.fixture
def cloud_client(monkeypatch, db_client):  # type: ignore[no-untyped-def]
    for k, v in {"GTS_DEPLOYMENT_MODE": "cloud", "GTS_API_HOST": "0.0.0.0", "GTS_AUTH_MODE": "users",  # noqa: S104
                 "GTS_CORS_ORIGINS": '["https://gts.example.com"]', "GTS_TRUST_PROXY_HEADERS": "true"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    from fastapi.testclient import TestClient

    from app.database.session import get_session

    app = create_app()
    app.dependency_overrides[get_session] = db_client.app.dependency_overrides[get_session]
    yield TestClient(app, base_url="https://testserver"), TestClient(app)  # https client, plain-http client
    get_settings.cache_clear()


def test_cloud_mode_owner_token_off_tls_hsts_docs(cloud_client) -> None:  # type: ignore[no-untyped-def]
    https, http = cloud_client
    assert https.get("/api/v1/strategies", headers=H).status_code == 401  # the local owner token is NOT accepted
    r = http.get("/api/v1/strategies", headers=H)
    assert r.status_code == 400 and "TLS_REQUIRED" in r.text
    assert http.get("/api/v1/health/live").status_code == 200  # probes stay reachable for the container health check
    assert http.get("/api/v1/strategies", headers=H | {"X-Forwarded-Proto": "https"}).status_code == 401  # via the proxy
    r = https.get("/api/v1/health/live")
    assert r.headers["strict-transport-security"].startswith("max-age=31536000")
    assert https.get("/api/docs").status_code in (400, 404) and https.get("/openapi.json").status_code == 404
    pre = https.options("/api/v1/strategies", headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"})
    assert pre.headers.get("access-control-allow-origin") is None
    pre = https.options("/api/v1/strategies", headers={"Origin": "https://gts.example.com", "Access-Control-Request-Method": "GET"})
    assert pre.headers.get("access-control-allow-origin") == "https://gts.example.com"


def test_env_secret_fallback_is_local_only(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("GTS_OPENROUTER_API_KEY", "server-wide-key")
    get_settings.cache_clear()
    assert S.get_secret("openrouter_api_key", str(uuid4())) == "server-wide-key"  # local desktop: allowed
    for k, v in {"GTS_DEPLOYMENT_MODE": "cloud", "GTS_API_HOST": "0.0.0.0", "GTS_AUTH_MODE": "users",  # noqa: S104
                 "GTS_CORS_ORIGINS": '["https://gts.example.com"]'}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    try:
        assert S.get_secret("openrouter_api_key", str(uuid4())) is None  # cloud: never shared between tenants
        S.set_secret("openrouter_api_key", "tenant-a-key", "tenant-a")
        assert S.get_secret("openrouter_api_key", "tenant-a") == "tenant-a-key"
        assert S.get_secret("openrouter_api_key", "tenant-b") is None
    finally:
        S.delete_secret("openrouter_api_key", "tenant-a")
        get_settings.cache_clear()


# ---------------------------------------------------------------------------------------------- headers / logs / audit
def test_security_headers(client) -> None:  # type: ignore[no-untyped-def]
    r = client.get("/api/v1/health/live")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["content-security-policy"].startswith("default-src 'none'") and r.headers["cache-control"] == "no-store"
    assert r.headers["referrer-policy"] == "no-referrer" and "x-request-id" in r.headers
    assert "strict-transport-security" not in r.headers  # local loopback mode has no TLS
    from app.core.http import UI_CSP

    assert "script-src 'self'" in UI_CSP and "unsafe-eval" not in UI_CSP and "frame-ancestors 'none'" in UI_CSP


def test_no_secrets_in_logs_or_audit(users_mode, db_client, caplog) -> None:  # type: ignore[no-untyped-def]
    assert "abc.def.ghi" not in redact("Authorization: Bearer abc.def.ghijklmnop")
    assert "hunter2" not in redact('{"password": "hunter2"}') and "S3CR3T" not in redact("token=S3CR3T")
    assert "JBSWY3DPEHPK3PXP" not in redact("otpauth://totp/GTS:a?secret=JBSWY3DPEHPK3PXP&issuer=GTS")
    c = db_client
    _mk(c, "a@example.com")
    with caplog.at_level(logging.DEBUG):
        c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "my-secret-attempt"})
        b = _login(c, "a@example.com")
    tok = b["Authorization"][7:]
    assert "my-secret-attempt" not in caplog.text and PW not in caplog.text and tok not in caplog.text
    with _db(c) as s:
        dump = repr([(a.action, a.entity_id, a.before, a.after) for a in s.scalars(select(AuditLog))])
        assert PW not in dump and "my-secret-attempt" not in dump and tok not in dump
        assert all(not (x.password_hash or "").startswith("correct") for x in s.scalars(select(User)))


def test_audit_log_has_no_write_route() -> None:
    for r in _routes():
        if "audit" in r.path:
            assert r.methods <= {"GET", "HEAD"}, (r.path, r.methods)


# ---------------------------------------------------------------------------------------------- RBAC on every route
PUBLIC = {("GET", "/api/v1/health/live"), ("GET", "/api/v1/health/ready"), ("GET", "/api/v1/auth/status"),
          ("POST", "/api/v1/auth/login")}


def _deps(dependant) -> set:  # type: ignore[no-untyped-def]
    out = {dependant.call}
    for d in dependant.dependencies:
        out |= _deps(d)
    return out


def _flatten(routes):  # type: ignore[no-untyped-def]
    """APIRoutes with their effective path / methods / dependant. FastAPI >= 0.16x wraps included routers lazily
    (_IncludedRouter -> _EffectiveRouteContext); older versions list APIRoute objects directly."""
    for r in routes:
        if isinstance(r, APIRoute) or (hasattr(r, "dependant") and hasattr(r, "methods") and hasattr(r, "path")):
            yield r
        elif hasattr(r, "effective_candidates"):
            yield from _flatten(r.effective_candidates())


def _routes():  # type: ignore[no-untyped-def]
    return list(_flatten(create_app().routes))


def test_every_route_requires_authentication_except_the_public_probes() -> None:
    routes = _routes()
    assert len(routes) > 100
    unauth = []
    for r in routes:
        for m in r.methods:
            if (m, r.path) not in PUBLIC and require_local_token not in _deps(r.dependant):
                unauth.append((m, r.path))
    assert unauth == []
    for m, p in PUBLIC:
        assert any(r.path == p and m in r.methods for r in routes)


def _fill(path: str) -> str:
    import re

    return re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)


def test_viewer_is_refused_on_every_mutating_route_and_admin_routes(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "v@example.com", role="viewer")
    vb = _login(c, "v@example.com")
    checked = 0
    for r in _routes():
        for m in r.methods - {"HEAD", "OPTIONS"}:
            if (m, r.path) in PUBLIC:
                continue
            self_service = r.path.startswith(("/api/v1/auth/logout", "/api/v1/auth/refresh", "/api/v1/auth/password",
                                              "/api/v1/auth/sessions", "/api/v1/auth/mfa/"))
            if m == "GET" and require_admin not in _deps(r.dependant):
                continue
            if self_service:
                continue
            res = c.request(m, _fill(r.path), headers=vb, json={})
            assert res.status_code == 403, (m, r.path, res.status_code, res.text[:200])
            checked += 1
    assert checked > 60


# ---------------------------------------------------------------------------------------------- tenant isolation
def _paper(c, h) -> dict:  # type: ignore[no-untyped-def]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=h).status_code == 200
    assert c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2650.0", "ask": "2650.3", "source": "test quote"}, headers=h).status_code == 200
    r = c.post("/api/v1/accounts", json={"alias": "Paper", "account_type": "PAPER", "currency": "USD", "initial_balance": "10000"}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_tenant_isolation_and_per_user_idempotency_key(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    _mk(c, "b@example.com")
    ha, hb = _login(c, "a@example.com"), _login(c, "b@example.com")
    acc_a, acc_b = _paper(c, ha), _paper(c, hb)
    body = {"symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2640.3", "idempotency_key": "same-key"}
    ra = c.post("/api/v1/execution/orders", json=body | {"account_id": acc_a["id"]}, headers=ha)
    assert ra.status_code == 200, ra.text
    rb = c.post("/api/v1/execution/orders", json=body | {"account_id": acc_b["id"]}, headers=hb)
    assert rb.status_code == 200, rb.text  # KNOWN_ISSUES #43: another tenant may use the same key
    assert rb.json()["order"]["id"] != ra.json()["order"]["id"] and not rb.json().get("idempotent_replay")
    assert c.post("/api/v1/execution/orders", json=body | {"account_id": acc_a["id"]}, headers=ha).json()["idempotent_replay"] is True
    # B sees none of A's data and cannot act on it
    assert [a["id"] for a in c.get("/api/v1/accounts", headers=hb).json()] == [acc_b["id"]]
    assert {o["id"] for o in c.get("/api/v1/execution/orders", headers=hb).json()} == {rb.json()["order"]["id"]}
    r = c.post("/api/v1/execution/orders", json=body | {"account_id": acc_a["id"], "idempotency_key": "other-key"}, headers=hb)
    assert r.status_code == 404, r.text
    assert c.post(f"/api/v1/execution/orders/{ra.json()['order']['id']}/cancel", headers=hb).status_code == 404
    pos_a = ra.json()["order"]["position_id"]
    assert c.post(f"/api/v1/execution/positions/{pos_a}/close", headers=hb).status_code == 404
    assert c.get(f"/api/v1/accounts/{acc_a['id']}/reconcile", headers=hb).status_code == 404
    c.post("/api/v1/live/approvals", json={"broker": "Fixture", "account_ref": "1", "symbols": ["XAUUSD"]}, headers=ha)
    assert c.get("/api/v1/live/approvals", headers=hb).json() == []
    actions_b = {a["action"] for a in c.get("/api/v1/audit", headers=hb).json()}
    assert "live.approval_requested" not in actions_b
    assert c.get("/api/v1/auth/sessions", headers=hb).json()[0]["current"] is True
    assert len(c.get("/api/v1/auth/sessions", headers=hb).json()) == 1


def test_cloud_database_secret_store_is_encrypted_and_per_user(monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    from sqlalchemy import create_engine, text

    from app.database.base import Base
    from app.database.session import get_engine

    url = f"sqlite+pysqlite:///{(tmp_path / 's.db').as_posix()}"
    Base.metadata.create_all(create_engine(url))
    monkeypatch.setenv("GTS_DATABASE_URL", url)
    monkeypatch.setenv("GTS_SECRET_BACKEND", "database")
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        with pytest.raises(S.SecretStoreUnavailable):
            S.set_secret("twelvedata_api_key", "tenant-a-key", "tenant-a")  # no encryption key: fail closed
        monkeypatch.setenv("GTS_DATA_ENCRYPTION_KEY", Fernet.generate_key().decode())
        get_settings.cache_clear()
        S.set_secret("twelvedata_api_key", "tenant-a-key", "tenant-a")
        assert S.get_secret("twelvedata_api_key", "tenant-a") == "tenant-a-key"
        assert S.get_secret("twelvedata_api_key", "tenant-b") is None
        with create_engine(url).connect() as c:
            stored = c.execute(text("SELECT value_enc FROM user_secrets")).scalar()
        assert stored and "tenant-a-key" not in stored
        S.delete_secret("twelvedata_api_key", "tenant-a")
        assert S.get_secret("twelvedata_api_key", "tenant-a") is None
    finally:
        get_settings.cache_clear()
        get_engine.cache_clear()
