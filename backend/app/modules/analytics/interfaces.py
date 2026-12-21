"""Interface for the analytics module. Performance metrics."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MetricsCalculator(Protocol):
    def compute(self, trades: list[dict]) -> dict: ...
