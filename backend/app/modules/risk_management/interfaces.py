"""Interface for the risk_management module. Independent pre-trade risk engine. AI cannot bypass it."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.schemas.contracts import Order


@runtime_checkable
class RiskEngine(Protocol):
    def check(self, order: Order) -> tuple[bool, list[str]]: ...
