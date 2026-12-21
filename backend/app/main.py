from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import backtests, datasets, health, instruments, market, strategies, trading
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import require_local_token


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="Gold Trading System API", version=__version__, docs_url="/api/docs" if settings.env != "production" else None
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["X-GTS-Token", "Content-Type"],
    )
    auth = [Depends(require_local_token)]
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(market.router, prefix="/api/v1", dependencies=auth)
    app.include_router(trading.router, prefix="/api/v1", dependencies=auth)
    app.include_router(strategies.router, prefix="/api/v1", dependencies=auth)
    app.include_router(backtests.router, prefix="/api/v1", dependencies=auth)
    app.include_router(instruments.router, prefix="/api/v1", dependencies=auth)
    app.include_router(datasets.router, prefix="/api/v1", dependencies=auth)
    return app


app = create_app()


def run() -> None:
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.api_host, port=s.api_port, log_level="info")


if __name__ == "__main__":
    run()
