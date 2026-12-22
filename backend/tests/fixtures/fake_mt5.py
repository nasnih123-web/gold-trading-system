"""FIXTURE: a fake `MetaTrader5` module for tests. It is NOT a terminal and NOT a broker; every value is invented test
data. It implements only the read functions the connector may call and records every call, so tests can prove that
nothing else (e.g. order_send / order_check) is ever touched. Failure modes simulate the real package's behaviour:
initialize() returning False, account_info() returning None, a different login/server, a terminal that is not connected
to the trade server, and a terminal restart (IPC link lost -> every call returns None with error -10004 until a new
initialize())."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

IPC_LOST = (-10004, "No IPC connection")


class FakeMT5:
    def __init__(self, login: int = 5012345, server: str = "Fixture-Demo") -> None:
        self.calls: list[str] = []
        self.login, self.server = login, server
        self.initialized = False
        self.fail_initialize = False
        self.account_none = False
        self.terminal_connected = True
        self.ipc_lost = False
        self.error: tuple[int, str] = (1, "Success")
        self.shutdowns = 0
        self.symbols = {"XAUUSD.m": SimpleNamespace(trade_contract_size=100.0, trade_tick_size=0.01, trade_tick_value=1.0, volume_min=0.01,
                                                     volume_step=0.01, volume_max=50.0, digits=2)}
        self.positions: list[Any] = [SimpleNamespace(ticket=11, symbol="XAUUSD.m", type=0, volume=0.1, price_open=2650.1, sl=2640.0, tp=2670.0,
                                                     profit=12.3, swap=-0.4, magic=0)]
        self.orders: list[Any] = [SimpleNamespace(ticket=21, symbol="XAUUSD.m", type=2, volume_current=0.2, price_open=2600.0, sl=2590.0, tp=0.0)]

    def __getattr__(self, name: str) -> Any:  # any function the fake does not define is a test failure
        raise AttributeError(f"FakeMT5 has no {name}: the read-only connector must not call it")

    def _lost(self) -> bool:
        if self.ipc_lost:
            self.error = IPC_LOST
            return True
        return False

    def initialize(self, **kw: Any) -> bool:
        self.calls.append("initialize")
        self.init_kwargs = kw
        if self.fail_initialize:
            self.error = (-6, "Terminal: Authorization failed")
            return False
        self.ipc_lost = False
        self.initialized = True
        self.error = (1, "Success")
        return True

    def shutdown(self) -> None:
        self.calls.append("shutdown")
        self.shutdowns += 1
        self.initialized = False

    def last_error(self) -> tuple[int, str]:
        self.calls.append("last_error")
        return self.error

    def version(self) -> tuple[int, int, str]:
        self.calls.append("version")
        return (500, 4000, "fixture")

    def terminal_info(self) -> Any:
        self.calls.append("terminal_info")
        if self._lost() or not self.initialized:
            return None
        return SimpleNamespace(connected=self.terminal_connected, build=4000, name="Fixture Terminal", company="Fixture Ltd")

    def account_info(self) -> Any:
        self.calls.append("account_info")
        if self._lost() or not self.initialized or self.account_none:
            return None
        return SimpleNamespace(login=self.login, server=self.server, currency="USD", balance=10000.0, equity=10012.3, margin=265.0,
                               margin_free=9747.3, margin_level=3778.2, leverage=100, trade_mode=0, company="Fixture Ltd")

    def symbol_info(self, name: str) -> Any:
        self.calls.append("symbol_info")
        if self._lost():
            return None
        return self.symbols.get(name)

    def positions_get(self) -> Any:
        self.calls.append("positions_get")
        return None if self._lost() else tuple(self.positions)

    def orders_get(self) -> Any:
        self.calls.append("orders_get")
        return None if self._lost() else tuple(self.orders)
