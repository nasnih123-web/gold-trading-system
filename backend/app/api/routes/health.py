from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import __version__
from app.core.safety import PHASE, trading_lock_status
from app.core.security import require_admin, require_local_token
from app.database.session import database_status, get_session
from app.schemas.contracts import ComponentHealth, SystemHealth, TradingLock

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    """Unauthenticated liveness probe used by the desktop shell supervisor."""
    return {"status": "ok"}


@router.get("/ready")
def ready() -> dict[str, str]:
    """Unauthenticated readiness probe (container health check / reverse proxy): database reachable and the schema
    revision. Reveals nothing else."""
    from fastapi import HTTPException
    from sqlalchemy import text

    from app.database.session import get_engine

    try:
        with get_engine().connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception as exc:  # noqa: BLE001 - report not-ready, never crash
        raise HTTPException(503, {"status": "not_ready", "detail": type(exc).__name__}) from exc
    return {"status": "ready", "schema": str(rev)}


@router.get("/metrics", dependencies=[Depends(require_local_token), Depends(require_admin)])
def metrics() -> dict:
    """In-process counters of this worker (requests by status class, TLS refusals, unhandled errors, latency sum).
    Admin only. For a multi-worker deployment scrape each worker or use the reverse-proxy metrics."""
    from app.core.http import METRICS

    return dict(METRICS)


@router.get("/system", response_model=SystemHealth, dependencies=[Depends(require_local_token)])
def system(session: Session = Depends(get_session)) -> SystemHealth:
    db = database_status()
    comps = [ComponentHealth(name="backend", status="up"),
             ComponentHealth(name="database", status=db["status"], detail=db.get("detail"))]
    reasons = list(trading_lock_status().reasons)
    if db["status"] != "up":
        for n in ("mt5_connector", "market_data", "ai_provider"):
            comps.append(ComponentHealth(name=n, status="unknown", detail="database down"))
    else:
        try:
            from app.api.routes.settings import connectors
            from app.services.owner import get_or_create_owner
            from app.services.trading import live_status

            cs = {c["name"]: c for c in connectors(session)}
            mt5 = next((c for c in cs.values() if c["kind"] == "broker"), None)
            comps.append(ComponentHealth(name="mt5_connector", status=(mt5 or {}).get("status", "NOT_CONFIGURED").lower(),
                                         detail=(mt5 or {}).get("detail")))
            iran = next((c for c in cs.values() if c["kind"] == "iran_market_data"), None)
            comps.append(ComponentHealth(name="market_data", status="manual" if iran and iran["status"] == "CONNECTED" else "demo",
                                         detail="Owner-entered quotes + synthetic DEMO" if iran and iran["status"] == "CONNECTED"
                                         else "Synthetic DEMO feed (no provider configured)"))
            ai_ok = any(c["kind"] == "ai" and c["status"] == "CONFIGURED" for c in cs.values())
            comps.append(ComponentHealth(name="ai_provider", status="configured" if ai_ok else "not_configured"))
            comps.append(ComponentHealth(name="telegram", status=cs["telegram"]["status"].lower()))
            reasons = live_status(session, get_or_create_owner(session))["reasons"]
        except Exception as exc:  # noqa: BLE001 - health must not crash
            session.rollback()
            have = {c.name for c in comps}
            for n in ("mt5_connector", "market_data", "ai_provider"):
                if n not in have:
                    comps.append(ComponentHealth(name=n, status="unknown", detail=type(exc).__name__))
    return SystemHealth(
        phase=PHASE,
        version=__version__,
        server_time_utc=datetime.now(UTC),
        components=comps,
        trading=TradingLock(locked=True, reasons=reasons),
    )
