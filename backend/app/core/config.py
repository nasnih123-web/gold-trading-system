"""Application settings. Values come from environment variables prefixed GTS_."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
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
    # Increment 9 - authentication / sessions / rate limiting / cloud hardening.
    session_ttl_hours: float = 12.0  # absolute lifetime of a session token
    session_idle_minutes: float = 60.0  # a session unused for this long expires
    rate_limit_backend: Literal["memory", "database"] = "memory"  # database = shared by every worker (cloud default)
    login_max_failures_per_account: int = 5
    login_max_attempts_per_ip: int = 30
    login_window_seconds: int = 300
    rate_limit_memory_max_keys: int = 10_000  # bound on the in-memory limiter (oldest keys are evicted)
    # Fernet key (urlsafe base64, 32 bytes) used to encrypt TOTP secrets at rest. MFA setup is refused without it.
    data_encryption_key: str = ""
    require_tls: bool = True  # cloud mode only: refuse plain-HTTP requests (health probes excepted)
    trust_proxy_headers: bool = False  # honour X-Forwarded-Proto / X-Forwarded-For from the reverse proxy
    error_webhook_url: str = ""  # optional error-reporting hook (exception type, route, request id only)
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

    @model_validator(mode="after")
    def _cloud_rules(self) -> Settings:
        if self.deployment_mode != "cloud":
            return self
        if self.auth_mode != "users":
            raise ValueError("Cloud mode requires GTS_AUTH_MODE=users (the local owner token is not accepted in cloud mode).")
        bad = [o for o in self.cors_origins if o == "*" or not o.startswith("https://") or "localhost" in o or "127.0.0.1" in o]
        if bad:
            raise ValueError(f"Cloud mode needs an explicit https CORS allowlist without wildcards or loopback origins: {bad}")
        if self.env == "production" and self.rate_limit_backend != "database":
            raise ValueError("Cloud production needs GTS_RATE_LIMIT_BACKEND=database (rate limits shared by all workers).")
        if self.env == "production" and not self.require_tls:
            raise ValueError("Cloud production cannot turn TLS enforcement off: GTS_REQUIRE_TLS=false is refused.")
        return self

    @field_validator("trading_enabled")
    @classmethod
    def _live_lock(cls, v: bool) -> bool:
        if v:
            raise ValueError("Live trading cannot be enabled by environment: this build contains no live order adapter.")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
