"""Interface for the strategies module. Strategy lifecycle and versioning."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.schemas.contracts import Strategy


@runtime_checkable
class StrategyRepository(Protocol):
    def list(self, user_id: UUID) -> list[Strategy]: ...
    def save_version(self, strategy: Strategy) -> Strategy: ...
