"""Authentication.

Two modes (GTS_AUTH_MODE):
* token (desktop, default): the desktop shell generates a random token per launch and passes it to the backend
  (env GTS_LOCAL_API_TOKEN) and to the WebView (Tauri command). Every request except the public probes and
  /auth/status, /auth/login must present it in `X-GTS-Token`. Constant-time comparison. Fail closed without a token.
* users (web panel / cloud): accounts with Argon2id password hashes. POST /auth/login returns a session token (only
  its SHA-256 is stored); requests send `Authorization: Bearer <token>`. Roles: owner/admin (read + write),
  viewer (read only, plus its own session / password / MFA self-service).
  - Local mode: the X-GTS-Token still authenticates as the owner (it is the machine's admin secret).
  - Cloud mode (GTS_DEPLOYMENT_MODE=cloud): the owner token is NEVER accepted (Increment 9), only user sessions.

Sessions (Increment 9): absolute expiry (GTS_SESSION_TTL_HOURS), idle expiry (GTS_SESSION_IDLE_MINUTES), rotation
(POST /auth/refresh), revocation (logout, per-session, all-others, on password change, on deactivation / role change).
Passwords (Increment 9): Argon2id (argon2-cffi, RFC 9106 low-memory profile); PBKDF2-SHA256 hashes from earlier
versions still verify and are re-hashed to Argon2id at the next successful login.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets as pysecrets
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.base import utcnow
from app.database.session import get_session

current_user_id: ContextVar[UUID | None] = ContextVar("current_user_id", default=None)
current_role: ContextVar[str] = ContextVar("current_role", default="owner")
current_session_id: ContextVar[UUID | None] = ContextVar("current_session_id", default=None)

PBKDF2_ITERATIONS = 600_000
SESSION_TTL = timedelta(hours=12)  # default; the effective value is Settings.session_ttl_hours
LAST_SEEN_RESOLUTION = timedelta(seconds=60)  # write last_seen_at at most once a minute per session
# Argon2id, RFC 9106 second recommended option (64 MiB, t=3, p=4).
_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16)

# Paths a read-only (viewer) session may POST/PUT/DELETE: its own sign-out, rotation, password, sessions and MFA.
SELF_SERVICE = ("/api/v1/auth/logout", "/api/v1/auth/refresh", "/api/v1/auth/password", "/api/v1/auth/sessions",
                "/api/v1/auth/mfa/")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def hash_password_pbkdf2(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Legacy format (v1.0.0). Kept only so tests can create old hashes and prove the migration path."""
    salt = pysecrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    if stored.startswith("$argon2"):
        try:
            return _ph.verify(stored, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
    try:
        algo, iters, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
    return hmac.compare_digest(dk.hex(), digest)


def needs_rehash(stored: str | None) -> bool:
    if not stored:
        return False
    if not stored.startswith("$argon2"):
        return True  # legacy PBKDF2
    try:
        return _ph.check_needs_rehash(stored)
    except InvalidHashError:
        return True


def new_session_token() -> tuple[str, str]:
    tok = pysecrets.token_urlsafe(32)
    return tok, hashlib.sha256(tok.encode()).hexdigest()


def token_sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _token_ok(given: str | None, expected: str) -> bool:
    return bool(given) and bool(expected) and hmac.compare_digest(given.encode(), expected.encode())  # type: ignore[union-attr]


def client_ip(request: Request, settings: Settings) -> str:
    """Client address. Behind the reverse proxy (GTS_TRUST_PROXY_HEADERS=true) the last X-Forwarded-For hop - the
    address the proxy itself saw - is used; a client-supplied header is never trusted otherwise."""
    if settings.trust_proxy_headers:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[-1].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _aware(dt):  # type: ignore[no-untyped-def]
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=UTC)


def session_state(sess, now: datetime, settings: Settings) -> str:  # type: ignore[no-untyped-def]
    """ACTIVE | REVOKED | EXPIRED | IDLE_EXPIRED."""
    if sess.revoked_at is not None:
        return "REVOKED"
    if _aware(sess.expires_at) <= now:
        return "EXPIRED"
    seen = _aware(sess.last_seen_at) or _aware(sess.created_at)
    if seen is not None and now - seen > timedelta(minutes=settings.session_idle_minutes):
        return "IDLE_EXPIRED"
    return "ACTIVE"


async def require_local_token(
    request: Request,
    x_gts_token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_session),
) -> None:
    """Authenticate the request and record who it is (contextvars read by services.owner)."""
    current_user_id.set(None)
    current_session_id.set(None)
    expected = settings.local_api_token
    if settings.deployment_mode != "cloud" and _token_ok(x_gts_token, expected):
        current_role.set("owner")
        return  # owner (local admin secret); never in cloud mode
    if settings.auth_mode == "users" and authorization and authorization.lower().startswith("bearer "):
        from app.models import User, UserSession

        sess = db.scalar(select(UserSession).where(UserSession.token_sha256 == token_sha(authorization[7:].strip())))
        now = utcnow()
        if sess and session_state(sess, now, settings) == "ACTIVE":
            user = db.get(User, sess.user_id)
            if user and user.is_active:
                path = request.url.path
                read_only_ok = request.method in ("GET", "HEAD", "OPTIONS") or path.startswith(SELF_SERVICE)
                if user.role == "viewer" and not read_only_ok:
                    raise HTTPException(status.HTTP_403_FORBIDDEN, "Read-only account.")
                if sess.last_seen_at is None or now - _aware(sess.last_seen_at) >= LAST_SEEN_RESOLUTION:
                    sess.last_seen_at = now
                    db.commit()
                current_user_id.set(user.id)
                current_role.set(user.role)
                current_session_id.set(sess.id)
                return
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired or invalid. Sign in again.")
    if settings.deployment_mode == "cloud":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in required.")
    if not expected and settings.auth_mode == "token":
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "API token not configured (fail closed).")
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing local API token.")


def require_admin() -> None:
    if current_role.get() not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only.")


def require_owner() -> None:
    if current_role.get() != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Owner only.")
