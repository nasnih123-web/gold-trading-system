"""Interface for the instruments module. Instrument registry and symbol specifications."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.schemas.contracts import Instrument


@runtime_checkable
class InstrumentRepository(Protocol):
    def list(self) -> list[Instrument]: ...
    def get(self, symbol: str) -> Instrument | None: ...
