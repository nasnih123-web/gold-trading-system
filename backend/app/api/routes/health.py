from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from app import __version__
from app.core.safety import PHASE, trading_lock_status
from app.core.security import require_local_token
from app.database.session import database_status
from app.schemas.contracts import ComponentHealth, SystemHealth, TradingLock

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    """Unauthenticated liveness probe used by the desktop shell supervisor."""
    return {"status": "ok"}


@router.get("/system", response_model=SystemHealth, dependencies=[Depends(require_local_token)])
def system() -> SystemHealth:
    db = database_status()
    lock = trading_lock_status()
    return SystemHealth(
        phase=PHASE,
        version=__version__,
        server_time_utc=datetime.now(UTC),
        components=[
            ComponentHealth(name="backend", status="up"),
            ComponentHealth(name="database", status=db["status"], detail=db.get("detail")),
            ComponentHealth(name="mt5_connector", status="not_configured", detail="Phase 1+"),
            ComponentHealth(name="market_data", status="demo", detail="Synthetic DEMO feed"),
            ComponentHealth(name="ai_provider", status="not_configured", detail="Phase 1+"),
        ],
        trading=TradingLock(locked=lock.locked, reasons=list(lock.reasons)),
    )
