from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import (
    ai,
    auth,
    backtests,
    builder,
    chart,
    datasets,
    execution,
    forward,
    health,
    instruments,
    live,
    market,
    news,
    notifications,
    settings,
    strategies,
    trading,
)
from app.core.config import get_settings
from app.core.http import SecurityMiddleware
from app.core.logging import configure_logging
from app.core.security import require_local_token


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    cfg = get_settings()
    stop = asyncio.Event()
    tasks = []
    if cfg.env != "test" and cfg.paper_process_interval_seconds > 0:
        from app.services.paper_loop import loop

        tasks.append(asyncio.create_task(loop(cfg.paper_process_interval_seconds, stop)))
    if cfg.env != "test" and cfg.market_poll_interval_seconds > 0:
        from app.services import market_feed

        tasks.append(asyncio.create_task(market_feed.loop(cfg.market_poll_interval_seconds, stop)))
    if cfg.env != "test" and cfg.news_poll_interval_seconds > 0:
        from app.services import news_feed

        tasks.append(asyncio.create_task(news_feed.loop(cfg.news_poll_interval_seconds, stop)))
    if cfg.env != "test" and cfg.forward_process_interval_seconds > 0:
        from app.services import forward as forward_service

        tasks.append(asyncio.create_task(forward_service.loop(cfg.forward_process_interval_seconds, stop)))
    try:
        yield
    finally:
        stop.set()
        for t in tasks:
            await t
        from app.modules.connectors.registry import shutdown_all

        shutdown_all()  # release the MT5 terminal link (Increment 7)


def create_app() -> FastAPI:
    configure_logging()
    cfg = get_settings()
    app = FastAPI(
        title="Gold Trading System API", version=__version__,
        docs_url="/api/docs" if cfg.env != "production" and cfg.deployment_mode != "cloud" else None, redoc_url=None,
        openapi_url="/openapi.json" if cfg.deployment_mode != "cloud" else None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["X-GTS-Token", "Content-Type", "Authorization"],
    )
    app.add_middleware(SecurityMiddleware, settings=cfg)  # outermost: headers on every response, TLS check first
    auth_dep = [Depends(require_local_token)]
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.public, prefix="/api/v1")
    app.include_router(auth.private, prefix="/api/v1")
    for r in (market.router, trading.router, strategies.router, backtests.router, instruments.router, instruments.fx_router,
              datasets.router, execution.router, settings.router, ai.router, notifications.router, notifications.audit_router,
              news.router, chart.router, builder.router, forward.router, live.router):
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
