"""Interface for the market_data module. Market data ingestion and validation."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from app.schemas.contracts import MarketData


@runtime_checkable
class MarketDataProvider(Protocol):
    async def get_latest(self, symbol: str) -> MarketData | None: ...
    async def get_candles(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> list[dict]: ...
    def provider_id(self) -> str: ...
