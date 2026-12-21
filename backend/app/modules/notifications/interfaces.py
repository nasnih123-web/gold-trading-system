"""Interface for the notifications module. In-app + Telegram notifications."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Notifier(Protocol):
    async def send(self, channel: str, title: str, body: str) -> None: ...
