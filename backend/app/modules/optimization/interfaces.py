"""Interface for the optimization module. Parameter optimization with walk-forward/OOS guards (Phase 2+)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Optimizer(Protocol):
    def optimize(self, strategy_id: str, space: dict) -> dict: ...
