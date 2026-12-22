"""In-memory broker SIMULATOR (Increment 8). Data class: FIXTURE. Not a broker, not a demo account, never live.

It implements the BrokerAdapter contract so the coordinator, the order lifecycle and reconciliation can be tested,
including the failure modes that matter for live safety:

* `fail_next_submit = "before_receipt"`  - the request never reaches the "broker" (connection drops first);
* `fail_next_submit = "after_receipt"`   - the "broker" accepts/fills the order, then the acknowledgement is lost;
* `fail_next_submit = "timeout"`         - like after_receipt but raises BrokerTimeout;
* `fail_next_submit = "reject"`          - a definite rejection;
* `fail_queries = True`                  - status queries fail (reconciliation must stay UNKNOWN / fail closed);
* `connected = False`                    - every call raises BrokerDisconnected;
* `inject_external_order(...)` / `inject_position(...)` - state the ledger does not know (mismatch tests).

Market orders fill immediately at `fill_price` (a FIXTURE number given by the test); LIMIT/STOP orders stay ACCEPTED.
`receipts[client_order_id]` counts how many times the simulated broker received an id - tests assert it never
exceeds 1 (no duplicate order).
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal

from app.modules.execution.broker import (
    AccountState,
    AdapterHealth,
    BrokerAdapter,
    BrokerAuthError,
    BrokerCredentials,
    BrokerDisconnected,
    BrokerError,
    BrokerOrderRequest,
    BrokerOrderStatus,
    BrokerPosition,
    BrokerRejected,
    BrokerTimeout,
    SymbolSpec,
)
from app.modules.execution.lifecycle import OrderState

D = Decimal


class SimulatorBroker(BrokerAdapter):
    name = "simulator"
    live_capable = False  # never; the gate also refuses it by class
    data_class = "FIXTURE"

    def __init__(self, fill_price: Decimal | None = None, account_currency: str = "USD") -> None:
        self.fill_price = fill_price
        self.account_currency = account_currency
        self.connected = False
        self.authenticated = False
        self.fail_next_submit: str | None = None
        self.fail_next_cancel: str | None = None
        self.fail_queries = False
        self.receipts: Counter[str] = Counter()
        self._orders: dict[str, BrokerOrderStatus] = {}
        self._positions: dict[tuple[str, str], Decimal] = {}
        self._seq = 0
        self._meta: dict[str, BrokerOrderRequest] = {}
        self.last_error: str | None = None

    # ------------------------------------------------------------------ helpers
    def _now(self) -> datetime:
        return datetime.now(UTC)

    def _require_link(self) -> None:
        if not self.connected:
            self.last_error = "DISCONNECTED"
            raise BrokerDisconnected("simulator link is down")
        if not self.authenticated:
            raise BrokerAuthError("simulator session is not authenticated")

    def _book_fill(self, symbol: str, side: str, volume: Decimal) -> None:
        key = (symbol, side)
        self._positions[key] = self._positions.get(key, D(0)) + volume

    # ------------------------------------------------------------------ contract
    def connect(self) -> AdapterHealth:
        self.connected = True
        return self.health()

    def authenticate(self, credentials: BrokerCredentials) -> AdapterHealth:
        if not self.connected:
            raise BrokerDisconnected("connect first")
        if not credentials.login or not credentials.server:
            raise BrokerAuthError("login and server are required")
        self.authenticated = True
        return self.health()

    def account_state(self) -> AccountState:
        self._require_link()
        return AccountState(account_ref="SIM-0001", currency=self.account_currency, balance=D(0), equity=D(0), margin=D(0),
                            free_margin=D(0), leverage=None, trade_mode="SIMULATOR", as_of=self._now())

    def symbol_spec(self, symbol: str) -> SymbolSpec | None:
        self._require_link()
        return None  # the simulator vouches for no contract specification

    def submit(self, request: BrokerOrderRequest) -> BrokerOrderStatus:
        mode, self.fail_next_submit = self.fail_next_submit, None
        if mode == "before_receipt":
            self.connected = False
            raise BrokerDisconnected("link dropped before the request reached the broker")
        self._require_link()
        if mode == "reject":
            raise BrokerRejected("simulated rejection", code="REJECTED")
        if request.client_order_id in self._orders:
            # A real broker may or may not dedupe; the simulator dedupes but records the duplicate receipt.
            self.receipts[request.client_order_id] += 1
            return self._orders[request.client_order_id]
        self.receipts[request.client_order_id] += 1
        self._seq += 1
        boid = f"SIM-{self._seq:06d}"
        if request.order_type == "MARKET":
            if self.fill_price is None:
                st = BrokerOrderStatus(request.client_order_id, boid, OrderState.REJECTED, reason="NO_PRICE", as_of=self._now())
            else:
                st = BrokerOrderStatus(request.client_order_id, boid, OrderState.FILLED, request.volume, self.fill_price,
                                       as_of=self._now())
                self._book_fill(request.symbol, request.side, request.volume)
        else:
            st = BrokerOrderStatus(request.client_order_id, boid, OrderState.ACCEPTED, as_of=self._now())
        self._orders[request.client_order_id] = st
        self._meta[request.client_order_id] = request
        if mode == "after_receipt":
            self.connected = False
            raise BrokerDisconnected("acknowledgement lost after the broker received the request")
        if mode == "timeout":
            raise BrokerTimeout("no acknowledgement within the timeout")
        return st

    def cancel(self, client_order_id: str) -> BrokerOrderStatus:
        mode, self.fail_next_cancel = self.fail_next_cancel, None
        self._require_link()
        st = self._orders.get(client_order_id)
        if st is None:
            raise BrokerRejected("unknown order", code="UNKNOWN_ORDER")
        if st.state not in (OrderState.ACCEPTED, OrderState.PARTIALLY_FILLED):
            raise BrokerRejected(f"order is {st.state}", code="NOT_CANCELLABLE")
        new = BrokerOrderStatus(client_order_id, st.broker_order_id, OrderState.CANCELLED, st.filled_volume, st.avg_fill_price,
                                as_of=self._now())
        self._orders[client_order_id] = new
        if mode == "after_receipt":
            self.connected = False
            raise BrokerDisconnected("cancel acknowledgement lost")
        return new

    def order_status(self, client_order_id: str) -> BrokerOrderStatus | None:
        self._require_link()
        if self.fail_queries:
            raise BrokerError("status query failed", code="QUERY_FAILED")
        return self._orders.get(client_order_id)

    def position_status(self) -> list[BrokerPosition]:
        self._require_link()
        if self.fail_queries:
            raise BrokerError("position query failed", code="QUERY_FAILED")
        return [BrokerPosition(sym, side, vol) for (sym, side), vol in sorted(self._positions.items()) if vol != 0]

    def open_orders(self) -> list[BrokerOrderStatus]:
        self._require_link()
        if self.fail_queries:
            raise BrokerError("order query failed", code="QUERY_FAILED")
        return [o for o in self._orders.values() if o.state in (OrderState.ACCEPTED, OrderState.PARTIALLY_FILLED)]

    def disconnect(self) -> None:
        self.connected = False
        self.authenticated = False

    def health(self) -> AdapterHealth:
        return AdapterHealth(self.connected, self.authenticated, self.last_error, {"data_class": self.data_class})

    # ------------------------------------------------------------------ test controls (simulated broker-side events)
    def reconnect(self) -> None:
        self.connected = True
        self.authenticated = True

    def fill_working(self, client_order_id: str, price: Decimal) -> None:
        st = self._orders[client_order_id]
        req = self._meta[client_order_id]
        self._orders[client_order_id] = BrokerOrderStatus(client_order_id, st.broker_order_id, OrderState.FILLED, req.volume, price,
                                                          as_of=self._now())
        self._book_fill(req.symbol, req.side, req.volume)

    def inject_external_order(self, client_order_id: str, symbol: str = "XAUUSD", volume: Decimal = D("0.10")) -> None:
        self._seq += 1
        self._orders[client_order_id] = BrokerOrderStatus(client_order_id, f"EXT-{self._seq:06d}", OrderState.ACCEPTED, as_of=self._now())
        self._meta[client_order_id] = BrokerOrderRequest(client_order_id, symbol, "BUY", "LIMIT", volume, D(1))

    def inject_position(self, symbol: str, side: str, volume: Decimal) -> None:
        self._book_fill(symbol, side, volume)
