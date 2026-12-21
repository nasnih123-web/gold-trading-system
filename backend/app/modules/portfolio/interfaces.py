"""Interface for the portfolio module. Accounts, positions and balances."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PortfolioSource(Protocol):
    def accounts(self) -> list[dict]: ...
    def positions(self, account_id: str) -> list[dict]: ...
