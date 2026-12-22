"""Settings: secrets (write-only, OS keychain), connector configuration, live-trading switch, connector status."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core import secrets
from app.core.security import require_admin
from app.database.session import get_session
from app.models import AuditLog
from app.modules.connectors.iran import ManualQuotesProvider, NotConfiguredIranProvider
from app.modules.connectors.registry import broker_for
from app.modules.notifications.telegram import TelegramError, send_message
from app.services.owner import get_or_create_owner
from app.services.quotes import manual_quotes
from app.services.settings_store import get_setting, set_setting

router = APIRouter(prefix="/settings", tags=["settings"])
KEYS = ("mt5", "telegram", "ai", "live_trading_enabled", "general")


def _uk(db: Session) -> str:
    return str(get_or_create_owner(db).id)


@router.get("")
def get_all(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    return {k: get_setting(db, user, k, None) for k in KEYS} | {"secrets": secrets.status(str(user.id))}


class SecretIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = Field(min_length=4, max_length=4000)


@router.put("/secrets/{name}", dependencies=[Depends(require_admin)])
def put_secret(name: str, body: SecretIn, db: Session = Depends(get_session)) -> dict:
    if name not in secrets.NAMES:
        raise HTTPException(404, "unknown secret")
    user = get_or_create_owner(db)
    try:
        secrets.set_secret(name, body.value.strip(), str(user.id))
    except secrets.SecretStoreUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="secret.set", entity_type="secret", entity_id=name))
    db.commit()
    return {"name": name, "configured": True}


@router.delete("/secrets/{name}", dependencies=[Depends(require_admin)])
def del_secret(name: str, db: Session = Depends(get_session)) -> dict:
    if name not in secrets.NAMES:
        raise HTTPException(404, "unknown secret")
    user = get_or_create_owner(db)
    secrets.delete_secret(name, str(user.id))
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="secret.delete", entity_type="secret", entity_id=name))
    db.commit()
    return {"name": name, "configured": bool(secrets.get_secret(name, str(user.id)))}


class Mt5In(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    login: str | None = Field(default=None, max_length=20, pattern=r"^\d*$")
    server: str | None = Field(default=None, max_length=120)
    terminal_path: str | None = Field(default=None, max_length=400)
    symbol_map: dict[str, str] = Field(default_factory=dict)
    symbol_suffix: str | None = Field(default=None, max_length=20, pattern=r"^[A-Za-z0-9._#-]*$")
    stale_after_seconds: int = Field(default=30, ge=5, le=3600)
    timeout_ms: int = Field(default=10000, ge=1000, le=120000)


class TelegramIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    chat_id: str | None = Field(default=None, max_length=40)
    categories: list[Literal["SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM", "API"]] = [
        "SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM"]


class AiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order: list[Literal["openrouter", "groq"]] = ["openrouter", "groq"]
    models: dict[str, str] = Field(default_factory=dict)
    timeout_s: float = Field(default=30, ge=5, le=120)
    monthly_request_limit: int | None = Field(default=None, ge=1, le=1_000_000)


class GeneralIn(BaseModel):
    model_config = ConfigDict(extra="allow")


@router.put("/mt5", dependencies=[Depends(require_admin)])
def put_mt5(body: Mt5In, db: Session = Depends(get_session)) -> dict:
    set_setting(db, get_or_create_owner(db), "mt5", body.model_dump())
    db.commit()
    return body.model_dump()


@router.put("/telegram", dependencies=[Depends(require_admin)])
def put_telegram(body: TelegramIn, db: Session = Depends(get_session)) -> dict:
    set_setting(db, get_or_create_owner(db), "telegram", body.model_dump())
    db.commit()
    return body.model_dump()


@router.put("/ai", dependencies=[Depends(require_admin)])
def put_ai(body: AiIn, db: Session = Depends(get_session)) -> dict:
    set_setting(db, get_or_create_owner(db), "ai", body.model_dump())
    db.commit()
    return body.model_dump()


@router.put("/general")
def put_general(body: GeneralIn, db: Session = Depends(get_session)) -> dict:
    v = body.model_dump()
    if len(str(v)) > 20_000:
        raise HTTPException(422, "too large")
    set_setting(db, get_or_create_owner(db), "general", v, audit=False)
    db.commit()
    return v


class LiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    phrase: str = ""


@router.put("/live-trading", dependencies=[Depends(require_admin)])
def put_live(body: LiveIn, db: Session = Depends(get_session)) -> dict:
    """Owner's explicit live-trading switch (default OFF). Turning it on needs the typed phrase and confirmed risk limits.
    Even when on, this build refuses live orders (no live adapter) - see /execution/status."""
    from app.services.trading import live_status

    user = get_or_create_owner(db)
    if body.enabled:
        if body.phrase.strip() != "ENABLE LIVE TRADING":
            raise HTTPException(422, 'type "ENABLE LIVE TRADING" to switch it on')
        st = live_status(db, user)
        if any(r.startswith("RISK_NOT_CONFIRMED") for r in st["reasons"]):
            raise HTTPException(409, "confirm your risk limits first (Risk page)")
    set_setting(db, user, "live_trading_enabled", body.enabled)
    db.commit()
    return live_status(db, user)


@router.post("/telegram/test", dependencies=[Depends(require_admin)])
def telegram_test(db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    cfg = get_setting(db, user, "telegram", {}) or {}
    token = secrets.get_secret("telegram_bot_token", str(user.id))
    if not token or not cfg.get("chat_id"):
        raise HTTPException(409, "NOT_CONFIGURED: save a bot token and a chat id first")
    try:
        send_message(token, str(cfg["chat_id"]), "Gold Trading System: test message. Live trading is OFF.")
    except TelegramError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"sent": True}


@router.get("/mt5/health")
def mt5_health(refresh: bool = True, db: Session = Depends(get_session)) -> dict[str, Any]:
    """Read-only MT5 connection health (Increment 7): status after a validated response, last successful sync, last
    error, terminal and masked account summary. The last successful sync is persisted so it survives a restart."""
    from app.modules.connectors.mt5 import MT5ReadConnector

    user = get_or_create_owner(db)
    b = broker_for(db, user)
    saved = get_setting(db, user, "mt5_health", {}) or {}
    if not isinstance(b, MT5ReadConnector):
        st = b.status()
        return {"connector": "mt5", "read_only": True, "status": st.status, "detail": st.detail,
                "last_successful_sync": saved.get("last_successful_sync"), "last_error": saved.get("last_error"),
                "validated_at": None, "terminal": None, "account": None, "reconnect_attempts": 0}
    h = b.health(refresh=refresh)
    if h["last_successful_sync"] is None:
        h["last_successful_sync"] = saved.get("last_successful_sync")
        h["last_successful_sync_source"] = "persisted (before this process started)" if saved.get("last_successful_sync") else None
    new = {"last_successful_sync": h["last_successful_sync"], "last_error": h["last_error"], "status": h["status"]}
    if new != saved:
        set_setting(db, user, "mt5_health", new, audit=False)
        db.commit()
    return h


@router.get("/connectors")
def connectors(db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    from app.modules.ai.gateway import PROVIDERS

    user = get_or_create_owner(db)
    uk = str(user.id)
    out = [broker_for(db, user).status().as_json() | {"kind": "broker"}]
    mq = manual_quotes(db, user)
    iran = ManualQuotesProvider(mq) if mq else NotConfiguredIranProvider()
    out.append(iran.status().as_json() | {"kind": "iran_market_data"})
    for p, cfg in PROVIDERS.items():
        out.append({"name": p, "kind": "ai", "status": "CONFIGURED" if secrets.get_secret(cfg["secret"], uk) else "NOT_CONFIGURED",
                    "detail": None, "capabilities": ["chat"]})
    tg = get_setting(db, user, "telegram", {}) or {}
    tg_ok = bool(secrets.get_secret("telegram_bot_token", uk) and tg.get("chat_id"))
    out.append({"name": "telegram", "kind": "notifications", "status": ("ENABLED" if tg.get("enabled") else "CONFIGURED")
                if tg_ok else "NOT_CONFIGURED", "detail": None, "capabilities": ["send"]})
    out.append({"name": "news", "kind": "news", "status": "NOT_CONFIGURED",
                "detail": "No news/economic-calendar provider is configured in this build.", "capabilities": []})
    return out
