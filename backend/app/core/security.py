"""Authentication.

Two modes (GTS_AUTH_MODE):
* token (desktop, default): the desktop shell generates a random token per launch and passes it to the backend
  (env GTS_LOCAL_API_TOKEN) and to the WebView (Tauri command). Every request except /health/live and /auth/status
  must present it in `X-GTS-Token`. Constant-time comparison. Fail closed when no token is configured.
* users (web panel, Phase 4): local multi-user accounts. POST /auth/login returns a session token (only its SHA-256 is
  stored); requests send `Authorization: Bearer <token>`. Roles: owner/admin (read + write), viewer (read only).
  The local X-GTS-Token still authenticates as the owner (it is the machine's admin secret).
No cloud deployment is configured by this build; the API binds to loopback unless GTS_DEPLOYMENT_MODE=cloud.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets as pysecrets
from contextvars import ContextVar
from datetime import timedelta
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.base import utcnow
from app.database.session import get_session

current_user_id: ContextVar[UUID | None] = ContextVar("current_user_id", default=None)
current_role: ContextVar[str] = ContextVar("current_role", default="owner")

PBKDF2_ITERATIONS = 600_000
SESSION_TTL = timedelta(hours=12)


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = pysecrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algo, iters, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
    return hmac.compare_digest(dk.hex(), digest)


def new_session_token() -> tuple[str, str]:
    tok = pysecrets.token_urlsafe(32)
    return tok, hashlib.sha256(tok.encode()).hexdigest()


def _token_ok(given: str | None, expected: str) -> bool:
    return bool(given) and bool(expected) and hmac.compare_digest(given.encode(), expected.encode())  # type: ignore[union-attr]


async def require_local_token(
    request: Request,
    x_gts_token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_session),
) -> None:
    """Authenticate the request and record who it is (contextvar read by services.owner)."""
    expected = settings.local_api_token
    if _token_ok(x_gts_token, expected):
        current_role.set("owner")
        return  # owner (local admin secret)
    if settings.auth_mode == "users" and authorization and authorization.lower().startswith("bearer "):
        from app.models import User, UserSession

        sha = hashlib.sha256(authorization[7:].strip().encode()).hexdigest()
        sess = db.scalar(select(UserSession).where(UserSession.token_sha256 == sha))
        now = utcnow()
        if sess and sess.revoked_at is None and _aware(sess.expires_at) > now:
            user = db.get(User, sess.user_id)
            if user and user.is_active:
                read_only_ok = request.method in ("GET", "HEAD", "OPTIONS") or request.url.path.endswith("/auth/logout")
                if user.role == "viewer" and not read_only_ok:
                    raise HTTPException(status.HTTP_403_FORBIDDEN, "Read-only account.")
                current_user_id.set(user.id)
                current_role.set(user.role)
                return
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired or invalid. Sign in again.")
    if not expected and settings.auth_mode == "token":
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "API token not configured (fail closed).")
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing local API token.")


def _aware(dt):  # type: ignore[no-untyped-def]
    from datetime import UTC

    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def require_admin() -> None:
    if current_role.get() not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only.")
