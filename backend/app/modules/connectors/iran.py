"""Iranian market data providers (18K gold per gram, melted gold per mesghal, coins, free-market USD).

No provider has been chosen by the owner, and none is assumed reliable or licensed. Available sources:
* ManualQuotesProvider - quotes the owner types in (data_quality MANUAL, timestamped, with the source named);
* NotConfiguredIranProvider - the honest default.
A real HTTP adapter plugs in behind the same interface once a provider and its terms are chosen
(docs/integrations/IRANIAN_MARKET_DATA.md lists the evaluation criteria).
"""

from __future__ import annotations

from typing import Any, Protocol

from app.modules.connectors.broker import ConnectorStatus


class IranMarketDataProvider(Protocol):
    name: str

    def status(self) -> ConnectorStatus: ...

    def quotes(self) -> dict[str, dict[str, Any]]: ...


class NotConfiguredIranProvider:
    name = "none"

    def status(self) -> ConnectorStatus:
        return ConnectorStatus(self.name, "NOT_CONFIGURED", "No Iranian market data provider chosen; manual quotes can be entered.")

    def quotes(self) -> dict[str, dict[str, Any]]:
        return {}


class ManualQuotesProvider:
    name = "manual"

    def __init__(self, stored: dict[str, dict[str, Any]]) -> None:
        self._q = stored

    def status(self) -> ConnectorStatus:
        return ConnectorStatus(self.name, "CONNECTED" if self._q else "NOT_CONFIGURED",
                               f"{len(self._q)} owner-entered quote(s)" if self._q else "no manual quotes yet",
                               ["quotes"])

    def quotes(self) -> dict[str, dict[str, Any]]:
        return dict(self._q)
