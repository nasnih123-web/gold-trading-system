"""Interface for the execution module. Order execution contracts. Phase 0: NO implementation exists."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.schemas.contracts import Order


@runtime_checkable
class BrokerAdapter(Protocol):
    def submit(self, order: Order) -> Order: ...
    def cancel(self, provider_order_id: str) -> None: ...
    def reconcile(self) -> list[Order]: ...
