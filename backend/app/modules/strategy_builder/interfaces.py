"""Interface for the strategy_builder module. Rule definitions (visual/DSL/NL). Imported code is parsed only, never executed."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class StrategyCompiler(Protocol):
    def parse(self, source: str, source_type: str) -> dict: ...
    def validate(self, definition: dict) -> list[str]: ...
