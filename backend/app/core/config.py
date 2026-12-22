"""Application settings. Values come from environment variables prefixed GTS_."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GTS_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    deployment_mode: Literal["local", "cloud"] = "local"
    api_host: str = "127.0.0.1"
    api_port: int = 8765
    local_api_token: str = ""
    auth_mode: Literal["token", "users"] = "token"  # users = local multi-user login (web panel mode)
    serve_ui: bool = False  # serve the built web panel (frontend/dist) from the API process
    ui_dist: str = ""  # path to frontend/dist when serve_ui is true
    data_dir: str = ""
    database_url: str = "postgresql+psycopg://gts:gts_dev_password@127.0.0.1:5432/gts"
    # Environment-level live trading switch. Must stay false: this build has no live order adapter. Live trading
    # additionally needs the owner's explicit in-app enabling, confirmed risk limits and a configured broker.
    trading_enabled: bool = False
    # Paper engine loop: SL/TP and pending orders are evaluated every N seconds in the backend (0 = off; always off
    # when env=test so tests drive process_market explicitly).
    paper_process_interval_seconds: float = 5.0
    # Market-data poll (only providers the owner configured with a key are called) and news/calendar poll.
    market_poll_interval_seconds: float = 60.0
    news_poll_interval_seconds: float = 900.0
    # Increment 6: RUNNING LIVE forward tests are stepped every N seconds (0 = off; off when env=test).
    forward_process_interval_seconds: float = 30.0
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
        "tauri://localhost",
        "http://tauri.localhost",
    ]

    @field_validator("api_host")
    @classmethod
    def _loopback_in_local_mode(cls, v: str, info) -> str:  # type: ignore[no-untyped-def]
        mode = info.data.get("deployment_mode", "local")
        if mode == "local" and v not in LOOPBACK_HOSTS:
            raise ValueError("In local mode the API must bind to a loopback address only.")
        return v

    @field_validator("trading_enabled")
    @classmethod
    def _live_lock(cls, v: bool) -> bool:
        if v:
            raise ValueError("Live trading cannot be enabled by environment: this build contains no live order adapter.")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
