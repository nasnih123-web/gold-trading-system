"""Read-only broker connector interface.

This interface deliberately has NO method that sends, modifies or cancels an order. Live order routing is not part
of this build; see app/modules/execution for the paper engine and the live gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ConnectorStatus:
    name: str
    status: str  # NOT_CONFIGURED | NOT_AVAILABLE | CONNECTED | ERROR
    detail: str | None = None
    capabilities: list[str] = field(default_factory=list)

    def as_json(self) -> dict[str, Any]:
        return {"name": self.name, "status": self.status, "detail": self.detail, "capabilities": self.capabilities}


class BrokerReadConnector(Protocol):
    name: str

    def status(self) -> ConnectorStatus: ...

    def symbol_spec(self, symbol: str) -> dict[str, Any] | None:
        """Contract fields in GTS names: contract_size, tick_size, tick_value, min_volume, volume_step, max_volume,
        account_currency, tick_value_currency, leverage (account), margin_rate (optional)."""
        ...

    def account_info(self) -> dict[str, Any] | None: ...

    def positions(self) -> list[dict[str, Any]]: ...

    def pending_orders(self) -> list[dict[str, Any]]: ...


class NotConfiguredBroker:
    name = "none"

    def __init__(self, detail: str = "No broker connector is configured (Settings -> MT5).") -> None:
        self._detail = detail

    def status(self) -> ConnectorStatus:
        return ConnectorStatus(self.name, "NOT_CONFIGURED", self._detail)

    def symbol_spec(self, symbol: str) -> dict[str, Any] | None:
        return None

    def account_info(self) -> dict[str, Any] | None:
        return None

    def positions(self) -> list[dict[str, Any]]:
        return []

    def pending_orders(self) -> list[dict[str, Any]]:
        return []
