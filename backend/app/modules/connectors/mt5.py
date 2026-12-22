"""MetaTrader 5 READ-ONLY connector (Windows only, official `MetaTrader5` Python package).

* Status is NOT_CONFIGURED until the owner enables it in Settings -> MT5 (terminal path, login, server) and stores
  the password in the OS keychain. It is NOT_AVAILABLE when the `MetaTrader5` package or a Windows terminal is absent.
* Only read functions are used: initialize/login, account_info, symbol_info, positions_get, orders_get, shutdown.
  There is intentionally no order function anywhere in this module or this build.
* The package is imported lazily with importlib so the backend runs (and is tested) without it.
"""

from __future__ import annotations

import importlib
import sys
from decimal import Decimal
from typing import Any

from app.modules.connectors.broker import ConnectorStatus

MT5_MODULE = "MetaTrader5"


class MT5ReadConnector:
    name = "mt5"

    def __init__(self, config: dict[str, Any] | None, password: str | None) -> None:
        self.config = config or {}
        self.password = password
        self._mod: Any = None
        self._error: str | None = None

    @property
    def configured(self) -> bool:
        c = self.config
        return bool(c.get("enabled") and c.get("login") and c.get("server") and self.password)

    def _connect(self) -> Any:
        if self._mod is not None:
            return self._mod
        if sys.platform != "win32":
            raise RuntimeError("MetaTrader 5 terminal API is Windows-only")
        mod = importlib.import_module(MT5_MODULE)
        kwargs: dict[str, Any] = {"login": int(self.config["login"]), "password": self.password, "server": self.config["server"],
                                  "timeout": int(self.config.get("timeout_ms", 10000))}
        if self.config.get("terminal_path"):
            kwargs["path"] = self.config["terminal_path"]
        if not mod.initialize(**kwargs):
            raise RuntimeError(f"MT5 initialize failed: {mod.last_error()}")
        self._mod = mod
        return mod

    def status(self) -> ConnectorStatus:
        caps = ["account_info", "symbol_spec", "positions", "pending_orders"]
        if not self.configured:
            return ConnectorStatus(self.name, "NOT_CONFIGURED", "Enable MT5 and enter login, server and password in Settings.", caps)
        try:
            mod = self._connect()
            info = mod.account_info()
            return ConnectorStatus(self.name, "CONNECTED", f"read-only; server {getattr(info, 'server', '?')}", caps)
        except ModuleNotFoundError:
            return ConnectorStatus(self.name, "NOT_AVAILABLE", "Python package MetaTrader5 is not installed", caps)
        except Exception as exc:  # noqa: BLE001
            return ConnectorStatus(self.name, "ERROR", str(exc)[:300], caps)

    def symbol_spec(self, symbol: str) -> dict[str, Any] | None:
        if not self.configured:
            return None
        mod = self._connect()
        broker_symbol = (self.config.get("symbol_map") or {}).get(symbol, symbol)
        si = mod.symbol_info(broker_symbol)
        acc = mod.account_info()
        if si is None:
            return None
        d = lambda v: Decimal(str(v)) if v is not None else None  # noqa: E731
        return {
            "contract_size": d(si.trade_contract_size),
            "tick_size": d(si.trade_tick_size),
            "tick_value": d(si.trade_tick_value),
            "min_volume": d(si.volume_min),
            "volume_step": d(si.volume_step),
            "max_volume": d(si.volume_max),
            "account_currency": getattr(acc, "currency", None),
            # MT5 reports trade_tick_value already in the account (deposit) currency.
            "tick_value_currency": getattr(acc, "currency", None),
            "leverage": d(getattr(acc, "leverage", None)),
            "source": f"MT5 symbol_info({broker_symbol}) on {getattr(acc, 'server', '?')}",
        }

    def account_info(self) -> dict[str, Any] | None:
        if not self.configured:
            return None
        a = self._connect().account_info()
        if a is None:
            return None
        login = str(a.login)
        return {"login_masked": "****" + login[-3:], "server": a.server, "currency": a.currency, "balance": str(a.balance),
                "equity": str(a.equity), "margin": str(a.margin), "margin_free": str(a.margin_free), "leverage": a.leverage,
                "trade_mode": {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(a.trade_mode, str(a.trade_mode))}

    def positions(self) -> list[dict[str, Any]]:
        if not self.configured:
            return []
        rows = self._connect().positions_get() or ()
        return [{"ticket": str(p.ticket), "symbol": p.symbol, "side": "BUY" if p.type == 0 else "SELL", "volume": str(p.volume),
                 "entry_price": str(p.price_open), "stop_loss": str(p.sl), "take_profit": str(p.tp), "profit": str(p.profit)}
                for p in rows]

    def pending_orders(self) -> list[dict[str, Any]]:
        if not self.configured:
            return []
        rows = self._connect().orders_get() or ()
        return [{"ticket": str(o.ticket), "symbol": o.symbol, "volume": str(o.volume_current), "price": str(o.price_open)}
                for o in rows]
