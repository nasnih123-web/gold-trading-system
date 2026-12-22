"""Accounts, sessions and MFA for web panel / cloud mode (GTS_AUTH_MODE=users). See app/core/security.py.

Increment 9: Argon2id with rehash-on-login, per-account and per-IP login rate limits (bounded memory or shared
database backend), TOTP MFA, session rotation / listing / revocation, password change, sessions revoked when a
user is deactivated, demoted or has the password reset.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mfa
from app.core.config import Settings, get_settings
from app.core.ratelimit import account_key, ip_key, limiter_for
from app.core.security import (
    client_ip,
    current_role,
    current_session_id,
    hash_password,
    needs_rehash,
    new_session_token,
    require_admin,
    require_local_token,
    session_state,
    token_sha,
    verify_password,
)
from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, User, UserSession
from app.services.owner import get_or_create_owner

public = APIRouter(prefix="/auth", tags=["auth"])
private = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(require_local_token)])
Email = Annotated[str, Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")]
Password = Annotated[str, Field(min_length=10, max_length=200)]
# Same work for unknown accounts as for known ones (no user enumeration through response time).
_DUMMY_HASH = hash_password("timing-equaliser-not-a-password")


def _user_out(u: User) -> dict:
    return {"id": str(u.id), "email": u.email, "display_name": u.display_name, "role": u.role, "is_active": u.is_active,
            "has_password": bool(u.password_hash), "mfa_enabled": bool(u.totp_enabled)}


def _audit(db: Session, user_id: UUID | None, action: str, entity_id: str | None = None, **after: object) -> None:
    db.add(AuditLog(user_id=user_id, category="SECURITY", action=action, entity_type="user", entity_id=(entity_id or "")[:60] or None,
                    after=dict(after) or None))


def revoke_sessions(db: Session, user_id: UUID, reason: str, keep: UUID | None = None) -> int:
    n = 0
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))):
        if keep is not None and s.id == keep:
            continue
        s.revoked_at, s.revoke_reason = utcnow(), reason[:40]
        n += 1
    return n


def _issue(db: Session, user: User, request: Request, settings: Settings, with_mfa: bool) -> tuple[str, UserSession]:
    tok, sha = new_session_token()
    now = utcnow()
    s = UserSession(user_id=user.id, token_sha256=sha, created_at=now, last_seen_at=now,
                    expires_at=now + timedelta(hours=settings.session_ttl_hours), ip=client_ip(request, settings),
                    user_agent=(request.headers.get("user-agent") or "")[:200] or None, mfa=with_mfa)
    db.add(s)
    db.flush()
    return tok, s


@public.get("/status")
def auth_status(settings: Settings = Depends(get_settings)) -> dict:
    return {"mode": settings.auth_mode, "login_required": settings.auth_mode == "users"}


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    password: str = Field(min_length=1, max_length=200)
    totp: str | None = Field(default=None, max_length=12)


@public.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> dict:
    if settings.auth_mode != "users":
        raise HTTPException(409, "Login is only used in web panel mode (GTS_AUTH_MODE=users).")
    email = body.email.lower()
    ip = client_ip(request, settings)
    lim = limiter_for(db, settings)
    win = settings.login_window_seconds
    if lim.hit(ip_key(ip), win) > settings.login_max_attempts_per_ip or \
            lim.count(account_key(email), win) >= settings.login_max_failures_per_account:
        _audit(db, None, "auth.login_rate_limited", email[:60], ip=ip)
        db.commit()
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH) and user is not None
    if not ok or user is None or not user.is_active:
        lim.hit(account_key(email), win)
        _audit(db, user.id if user else None, "auth.login_failed", email[:60], ip=ip)
        db.commit()
        raise HTTPException(401, "Wrong email or password.")
    with_mfa = False
    if user.totp_enabled:
        if not body.totp:
            raise HTTPException(401, {"code": "MFA_REQUIRED", "message": "Enter the 6-digit code from your authenticator app."})
        try:
            secret = mfa.decrypt(user.totp_secret_enc or "", settings.data_encryption_key)
        except Exception as e:  # noqa: BLE001 - key missing or rotated: fail closed
            raise HTTPException(503, "MFA is enabled but the server cannot read the MFA secret (fail closed).") from e
        step = mfa.verify(secret, body.totp, user.totp_last_step)
        if step is None:
            lim.hit(account_key(email), win)
            _audit(db, user.id, "auth.mfa_failed", str(user.id), ip=ip)
            db.commit()
            raise HTTPException(401, {"code": "MFA_INVALID", "message": "Wrong or already used code."})
        user.totp_last_step, with_mfa = step, True
    lim.reset(account_key(email))
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
        _audit(db, user.id, "auth.password_rehashed", str(user.id), algorithm="argon2id")
    tok, s = _issue(db, user, request, settings, with_mfa)
    _audit(db, user.id, "auth.login", str(user.id), ip=ip, session=str(s.id), mfa=with_mfa)
    db.commit()
    return {"token": tok, "expires_at": s.expires_at.isoformat(), "idle_minutes": settings.session_idle_minutes, "user": _user_out(user)}


def _bearer_session(db: Session, authorization: str | None) -> UserSession | None:
    if authorization and authorization.lower().startswith("bearer "):
        return db.scalar(select(UserSession).where(UserSession.token_sha256 == token_sha(authorization[7:].strip())))
    return None


@private.post("/logout")
def logout(authorization: str | None = Header(default=None), db: Session = Depends(get_session)) -> dict:
    s = _bearer_session(db, authorization)
    if s and s.revoked_at is None:
        s.revoked_at, s.revoke_reason = utcnow(), "LOGOUT"
        _audit(db, s.user_id, "auth.logout", str(s.id))
        db.commit()
    return {"signed_out": True}


@private.post("/refresh")
def refresh(request: Request, authorization: str | None = Header(default=None), db: Session = Depends(get_session),
            settings: Settings = Depends(get_settings)) -> dict:
    """Session rotation: a new token replaces the current one, which is revoked at once."""
    s = _bearer_session(db, authorization)
    if s is None:
        raise HTTPException(409, "Only a signed-in session can be rotated.")
    user = db.get(User, s.user_id)
    assert user is not None
    tok, new = _issue(db, user, request, settings, s.mfa)
    s.revoked_at, s.revoke_reason = utcnow(), "ROTATED"
    _audit(db, user.id, "auth.session_rotated", str(new.id), previous=str(s.id))
    db.commit()
    return {"token": tok, "expires_at": new.expires_at.isoformat()}


@private.get("/me")
def me(db: Session = Depends(get_session)) -> dict:
    return _user_out(get_or_create_owner(db)) | {"session_role": current_role.get()}


def _session_out(s: UserSession, settings: Settings) -> dict:
    return {"id": str(s.id), "created_at": s.created_at.isoformat(), "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
            "expires_at": s.expires_at.isoformat(), "ip": s.ip, "user_agent": s.user_agent, "mfa": s.mfa,
            "state": session_state(s, utcnow(), settings), "revoke_reason": s.revoke_reason, "current": s.id == current_session_id.get()}


@private.get("/sessions")
def my_sessions(db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> list[dict]:
    user = get_or_create_owner(db)
    rows = db.scalars(select(UserSession).where(UserSession.user_id == user.id).order_by(UserSession.created_at.desc()).limit(50))
    return [_session_out(s, settings) for s in rows]


@private.delete("/sessions/{session_id}")
def revoke_my_session(session_id: UUID, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    s = db.get(UserSession, session_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(404, "session not found")
    if s.revoked_at is None:
        s.revoked_at, s.revoke_reason = utcnow(), "REVOKED_BY_USER"
        _audit(db, user.id, "auth.session_revoked", str(s.id))
        db.commit()
    return {"revoked": True}


@private.post("/sessions/revoke-others")
def revoke_other_sessions(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    n = revoke_sessions(db, user.id, "REVOKED_BY_USER", keep=current_session_id.get())
    _audit(db, user.id, "auth.sessions_revoked", str(user.id), count=n)
    db.commit()
    return {"revoked": n}


class PasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=200)
    new_password: Password


@private.post("/password")
def change_password(body: PasswordIn, request: Request, db: Session = Depends(get_session),
                    settings: Settings = Depends(get_settings)) -> dict:
    user = get_or_create_owner(db)
    lim = limiter_for(db, settings)
    key = account_key(user.email)
    if lim.count(key, settings.login_window_seconds) >= settings.login_max_failures_per_account:
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    if not user.password_hash or not verify_password(body.current_password, user.password_hash):
        lim.hit(key, settings.login_window_seconds)
        _audit(db, user.id, "auth.password_change_failed", str(user.id))
        db.commit()
        raise HTTPException(403, "Current password is wrong.")
    if body.new_password == body.current_password:
        raise HTTPException(422, "The new password must differ from the current one.")
    user.password_hash, user.password_changed_at = hash_password(body.new_password), utcnow()
    n = revoke_sessions(db, user.id, "PASSWORD_CHANGED", keep=current_session_id.get())
    _audit(db, user.id, "auth.password_changed", str(user.id), other_sessions_revoked=n)
    db.commit()
    return {"changed": True, "other_sessions_revoked": n}


# ---------------------------------------------------------------------------------------------- MFA (TOTP)
@private.post("/mfa/setup")
def mfa_setup(db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> dict:
    user = get_or_create_owner(db)
    if user.totp_enabled:
        raise HTTPException(409, "MFA is already enabled; disable it first to enrol a new device.")
    secret = mfa.new_secret()
    try:
        user.totp_secret_enc = mfa.encrypt(secret, settings.data_encryption_key)
    except mfa.MfaUnavailable as e:
        raise HTTPException(409, {"code": "MFA_KEY_NOT_CONFIGURED", "message": str(e)}) from e
    user.totp_last_step = None
    _audit(db, user.id, "auth.mfa_setup_started", str(user.id))
    db.commit()
    # The secret is shown once, to the signed-in user, so the authenticator app can be enrolled. Never logged.
    return {"secret": secret, "otpauth_uri": mfa.otpauth_uri(secret, user.email), "enabled": False}


class CodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=6, max_length=12)


def _verify_code(user: User, code: str, settings: Settings) -> int:
    if not user.totp_secret_enc:
        raise HTTPException(409, "Start MFA setup first.")
    try:
        secret = mfa.decrypt(user.totp_secret_enc, settings.data_encryption_key)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(409, {"code": "MFA_KEY_NOT_CONFIGURED", "message": "cannot read the MFA secret"}) from e
    step = mfa.verify(secret, code, user.totp_last_step)
    if step is None:
        raise HTTPException(422, {"code": "MFA_INVALID", "message": "Wrong or already used code."})
    return step


@private.post("/mfa/enable")
def mfa_enable(body: CodeIn, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> dict:
    user = get_or_create_owner(db)
    user.totp_last_step = _verify_code(user, body.code, settings)
    user.totp_enabled = True
    n = revoke_sessions(db, user.id, "MFA_ENABLED", keep=current_session_id.get())
    _audit(db, user.id, "auth.mfa_enabled", str(user.id), other_sessions_revoked=n)
    db.commit()
    return {"enabled": True, "other_sessions_revoked": n}


class MfaDisableIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=6, max_length=12)


@private.post("/mfa/disable")
def mfa_disable(body: MfaDisableIn, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> dict:
    user = get_or_create_owner(db)
    if not user.totp_enabled:
        return {"enabled": False}
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(403, "Password is wrong.")
    _verify_code(user, body.code, settings)
    user.totp_enabled, user.totp_secret_enc, user.totp_last_step = False, None, None
    _audit(db, user.id, "auth.mfa_disabled", str(user.id))
    db.commit()
    return {"enabled": False}


# ---------------------------------------------------------------------------------------------- user admin
class UserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    display_name: str = Field(min_length=1, max_length=120)
    password: Password
    role: Literal["admin", "viewer"] = "viewer"


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["owner", "admin", "viewer"] | None = None
    is_active: bool | None = None
    password: Password | None = None


@private.get("/users", dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_session)) -> list[dict]:
    get_or_create_owner(db)
    return [_user_out(u) for u in db.scalars(select(User).order_by(User.created_at))]


@private.post("/users", status_code=201, dependencies=[Depends(require_admin)])
def create_user(body: UserIn, db: Session = Depends(get_session)) -> dict:
    actor = get_or_create_owner(db)
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "email already exists")
    u = User(email=body.email.lower(), display_name=body.display_name, locale="fa", role=body.role,
             password_hash=hash_password(body.password), password_changed_at=utcnow())
    db.add(u)
    db.flush()
    db.add(AuditLog(user_id=actor.id, category="SECURITY", action="user.create", entity_type="user", entity_id=str(u.id),
                    after={"email": u.email, "role": u.role}))
    db.commit()
    return _user_out(u)


@private.put("/users/{uid}", dependencies=[Depends(require_admin)])
def update_user(uid: UUID, body: UserPatch, db: Session = Depends(get_session)) -> dict:
    actor = get_or_create_owner(db)
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "user not found")
    if body.role == "owner" and current_role.get() != "owner":
        raise HTTPException(403, "only the owner can grant owner")
    if u.role == "owner" and current_role.get() != "owner":
        raise HTTPException(403, "only the owner can change an owner account")
    if u.id == actor.id and body.is_active is False:
        raise HTTPException(409, "you cannot deactivate yourself")
    revoked = 0
    if body.role and body.role != u.role:
        u.role = body.role
        revoked += revoke_sessions(db, u.id, "ROLE_CHANGED")
    if body.is_active is not None:
        u.is_active = body.is_active
        if not body.is_active:
            revoked += revoke_sessions(db, u.id, "USER_DISABLED")
    if body.password:
        u.password_hash, u.password_changed_at = hash_password(body.password), utcnow()
        revoked += revoke_sessions(db, u.id, "PASSWORD_RESET")
    db.add(AuditLog(user_id=actor.id, category="SECURITY", action="user.update", entity_type="user", entity_id=str(u.id),
                    after={"role": u.role, "is_active": u.is_active, "password_changed": bool(body.password), "sessions_revoked": revoked}))
    db.commit()
    return _user_out(u) | {"sessions_revoked": revoked}


@private.get("/users/{uid}/sessions", dependencies=[Depends(require_admin)])
def user_sessions(uid: UUID, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> list[dict]:
    if db.get(User, uid) is None:
        raise HTTPException(404, "user not found")
    rows = db.scalars(select(UserSession).where(UserSession.user_id == uid).order_by(UserSession.created_at.desc()).limit(50))
    return [_session_out(s, settings) for s in rows]


@private.post("/users/{uid}/revoke-sessions", dependencies=[Depends(require_admin)])
def admin_revoke_sessions(uid: UUID, db: Session = Depends(get_session)) -> dict:
    actor = get_or_create_owner(db)
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "user not found")
    n = revoke_sessions(db, u.id, "REVOKED_BY_ADMIN")
    db.add(AuditLog(user_id=actor.id, category="SECURITY", action="user.sessions_revoked", entity_type="user", entity_id=str(u.id),
                    after={"count": n}))
    db.commit()
    return {"revoked": n}


def set_owner_password(db: Session, password: str) -> User:
    """CLI helper (gts_server.py --set-owner-password): gives the local owner a password for web panel mode."""
    owner = get_or_create_owner(db)
    owner.password_hash, owner.password_changed_at = hash_password(password), utcnow()
    owner.role = "owner"
    revoke_sessions(db, owner.id, "PASSWORD_RESET")
    db.add(AuditLog(user_id=owner.id, category="SECURITY", action="owner.password_set", entity_type="user", entity_id=str(owner.id)))
    db.commit()
    return owner
