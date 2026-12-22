from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import (
    ai,
    auth,
    backtests,
    datasets,
    execution,
    health,
    instruments,
    market,
    notifications,
    settings,
    strategies,
    trading,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import require_local_token


def create_app() -> FastAPI:
    configure_logging()
    cfg = get_settings()
    app = FastAPI(
        title="Gold Trading System API", version=__version__, docs_url="/api/docs" if cfg.env != "production" else None
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["X-GTS-Token", "Content-Type", "Authorization"],
    )
    auth_dep = [Depends(require_local_token)]
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.public, prefix="/api/v1")
    app.include_router(auth.private, prefix="/api/v1")
    for r in (market.router, trading.router, strategies.router, backtests.router, instruments.router, instruments.fx_router,
              datasets.router, execution.router, settings.router, ai.router, notifications.router, notifications.audit_router):
        app.include_router(r, prefix="/api/v1", dependencies=auth_dep)
    if cfg.serve_ui and cfg.ui_dist and Path(cfg.ui_dist, "index.html").exists():
        # Web panel mode: the same React build the desktop app uses, served by the API process (same origin).
        from fastapi.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=cfg.ui_dist, html=True), name="ui")
    return app


app = create_app()


def run() -> None:
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.api_host, port=s.api_port, log_level="info")


if __name__ == "__main__":
    run()
