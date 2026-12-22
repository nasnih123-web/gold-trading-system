"""Broker adapter contract for order routing (Increment 8, roadmap section 10.1).

This is the interface a future, broker-specific live adapter must implement. THIS BUILD CONTAINS NO LIVE ADAPTER:
the only implementation is `app.modules.execution.simulator.SimulatorBroker` (an in-memory simulator used by tests),
whose `live_capable` is False. The Live Safety Gate (app/services/live_gate.py) refuses any adapter that is not
listed in `live_gate.REAL_ADAPTERS`, which is empty, so the status stays LIVE_ADAPTER_NOT_INCLUDED.

Contract rules every adapter must honour
* `client_order_id` is the idempotency key at the broker: submitting the same id twice must never create two orders;
  the coordinator never re-sends an id whose outcome is unknown, it queries `order_status(client_order_id)` instead.
* Transport problems raise BrokerDisconnected / BrokerTimeout (outcome UNKNOWN); a definite refusal raises
  BrokerRejected (outcome REJECTED). Anything else raises BrokerError and is treated as UNKNOWN (fail closed).
* `order_status` returns None only when the broker positively reports that it does not know the id.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.modules.execution.lifecycle import OrderState


class BrokerError(Exception):
    """Unclassified broker failure: the outcome of the request is unknown (fail closed)."""

    code = "BROKER_ERROR"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code


class BrokerDisconnected(BrokerError):
    code = "DISCONNECTED"


class BrokerTimeout(BrokerError):
    code = "TIMEOUT"


class BrokerRejected(BrokerError):
    """The broker definitely refused the request (no order exists)."""

    code = "REJECTED"


class BrokerAuthError(BrokerError):
    code = "AUTH_FAILED"


@dataclass(frozen=True)
class BrokerCredentials:
    """Resolved at connect time from the secret store; never logged, never persisted by the coordinator."""

    login: str
    server: str
    secret_ref: str  # name of the secret in app.core.secrets, not the secret itself


@dataclass(frozen=True)
class AccountState:
    account_ref: str
    currency: str
    balance: Decimal
    equity: Decimal
    margin: Decimal
    free_margin: Decimal
    leverage: Decimal | None
    trade_mode: str  # DEMO | REAL | SIMULATOR
    as_of: datetime


@dataclass(frozen=True)
class SymbolSpec:
    symbol: str
    contract_size: Decimal
    tick_size: Decimal
    tick_value: Decimal
    min_volume: Decimal
    volume_step: Decimal
    max_volume: Decimal
    currency: str
    verification: str  # what the adapter can vouch for: PROVIDER_VERIFIED for a broker read, FIXTURE for the simulator


@dataclass(frozen=True)
class BrokerOrderRequest:
    client_order_id: str
    symbol: str
    side: str  # BUY | SELL
    order_type: str  # MARKET | LIMIT | STOP
    volume: Decimal
    price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None

    def as_json(self) -> dict[str, Any]:
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in self.__dict__.items()}


@dataclass(frozen=True)
class BrokerOrderStatus:
    client_order_id: str
    broker_order_id: str
    state: OrderState  # one of lifecycle.BROKER_REPORTABLE
    filled_volume: Decimal = Decimal(0)
    avg_fill_price: Decimal | None = None
    reason: str | None = None
    as_of: datetime | None = None


@dataclass(frozen=True)
class BrokerPosition:
    symbol: str
    side: str
    volume: Decimal
    avg_price: Decimal | None = None
    position_ref: str | None = None


@dataclass
class AdapterHealth:
    connected: bool
    authenticated: bool
    last_error: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class BrokerAdapter(ABC):
    """Order-routing adapter. Methods map 1:1 to roadmap section 10.1."""

    name: str = "abstract"
    # True only for an adapter that can reach a real broker. The gate additionally requires the class to be listed
    # in live_gate.REAL_ADAPTERS (empty in this build).
    live_capable: bool = False
    data_class: str = "UNDECLARED"

    @abstractmethod
    def connect(self) -> AdapterHealth: ...

    @abstractmethod
    def authenticate(self, credentials: BrokerCredentials) -> AdapterHealth: ...

    @abstractmethod
    def account_state(self) -> AccountState: ...

    @abstractmethod
    def symbol_spec(self, symbol: str) -> SymbolSpec | None: ...

    @abstractmethod
    def submit(self, request: BrokerOrderRequest) -> BrokerOrderStatus: ...

    @abstractmethod
    def cancel(self, client_order_id: str) -> BrokerOrderStatus: ...

    @abstractmethod
    def order_status(self, client_order_id: str) -> BrokerOrderStatus | None: ...

    @abstractmethod
    def position_status(self) -> list[BrokerPosition]: ...

    @abstractmethod
    def open_orders(self) -> list[BrokerOrderStatus]:
        """Every working order the broker holds (for reconciliation: orders the ledger does not know)."""

    @abstractmethod
    def disconnect(self) -> None: ...

    @abstractmethod
    def health(self) -> AdapterHealth: ...
