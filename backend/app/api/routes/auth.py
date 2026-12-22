"""Local accounts for web panel mode (GTS_AUTH_MODE=users). See app/core/security.py."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    SESSION_TTL,
    current_role,
    hash_password,
    new_session_token,
    require_admin,
    require_local_token,
    verify_password,
)
from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, User, UserSession
from app.services.owner import get_or_create_owner

public = APIRouter(prefix="/auth", tags=["auth"])
private = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(require_local_token)])
_attempts: dict[str, deque[float]] = defaultdict(deque)
MAX_ATTEMPTS, WINDOW_S = 5, 300
Email = Annotated[str, Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")]
Password = Annotated[str, Field(min_length=10, max_length=200)]


def _user_out(u: User) -> dict:
    return {"id": str(u.id), "email": u.email, "display_name": u.display_name, "role": u.role, "is_active": u.is_active,
            "has_password": bool(u.password_hash)}


@public.get("/status")
def auth_status(settings: Settings = Depends(get_settings)) -> dict:
    return {"mode": settings.auth_mode, "login_required": settings.auth_mode == "users"}


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    password: str = Field(min_length=1, max_length=200)


@public.post("/login")
def login(body: LoginIn, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)) -> dict:
    if settings.auth_mode != "users":
        raise HTTPException(409, "Login is only used in web panel mode (GTS_AUTH_MODE=users).")
    key = body.email.lower()
    q = _attempts[key]
    now = time.monotonic()
    while q and now - q[0] > WINDOW_S:
        q.popleft()
    if len(q) >= MAX_ATTEMPTS:
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    user = db.scalar(select(User).where(User.email == key))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        q.append(now)
        db.add(AuditLog(user_id=user.id if user else None, category="SECURITY", action="auth.login_failed", entity_type="user",
                        entity_id=key[:60]))
        db.commit()
        raise HTTPException(401, "Wrong email or password.")
    q.clear()
    tok, sha = new_session_token()
    expires = utcnow() + SESSION_TTL
    db.add(UserSession(user_id=user.id, token_sha256=sha, expires_at=expires))
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="auth.login", entity_type="user", entity_id=str(user.id)))
    db.commit()
    return {"token": tok, "expires_at": expires.isoformat(), "user": _user_out(user)}


@private.post("/logout")
def logout(authorization: str | None = Header(default=None), db: Session = Depends(get_session)) -> dict:
    import hashlib

    if authorization and authorization.lower().startswith("bearer "):
        sha = hashlib.sha256(authorization[7:].strip().encode()).hexdigest()
        s = db.scalar(select(UserSession).where(UserSession.token_sha256 == sha))
        if s:
            s.revoked_at = utcnow()
            db.commit()
    return {"signed_out": True}


@private.get("/me")
def me(db: Session = Depends(get_session)) -> dict:
    return _user_out(get_or_create_owner(db)) | {"session_role": current_role.get()}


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
             password_hash=hash_password(body.password))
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
    if u.id == actor.id and body.is_active is False:
        raise HTTPException(409, "you cannot deactivate yourself")
    if body.role:
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.password:
        u.password_hash = hash_password(body.password)
    db.add(AuditLog(user_id=actor.id, category="SECURITY", action="user.update", entity_type="user", entity_id=str(u.id),
                    after={"role": u.role, "is_active": u.is_active, "password_changed": bool(body.password)}))
    db.commit()
    return _user_out(u)


def set_owner_password(db: Session, password: str) -> User:
    """CLI helper (gts_server.py --set-owner-password): gives the local owner a password for web panel mode."""
    owner = get_or_create_owner(db)
    owner.password_hash = hash_password(password)
    owner.role = "owner"
    db.add(AuditLog(user_id=owner.id, category="SECURITY", action="owner.password_set", entity_type="user", entity_id=str(owner.id)))
    db.commit()
    return owner
