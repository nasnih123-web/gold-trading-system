"""Interface for the news module. Economic calendar and news sources."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class NewsSource(Protocol):
    async def events(self, start: str, end: str) -> list[dict]: ...
