"""Interface for the backtesting module. Backtest engine contracts (Phase 1+)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class BacktestEngine(Protocol):
    def run(self, strategy_id: str, config: dict) -> dict: ...
