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
    database_url: str = "postgresql+psycopg://gts:gts_dev_password@127.0.0.1:5432/gts"
    # Informational only in Phase 0: no order-routing code path exists.
    trading_enabled: bool = False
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
    def _phase0_lock(cls, v: bool) -> bool:
        if v:
            raise ValueError("Phase 0: trading cannot be enabled. No execution path exists.")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
