"""MetaTrader 5 READ-ONLY connector (Windows only, official `MetaTrader5` Python package). Increment 7 hardening.

Safety
* Only these package functions are ever called (READ_FUNCTIONS): initialize, shutdown, last_error, version,
  terminal_info, account_info, symbol_info, positions_get, orders_get. There is NO function that places, checks,
  modifies or closes an order anywhere in this module; tests/test_inc07_mt5.py checks this module's AST and greps the
  whole backend for the package's order functions.
* The package is imported lazily, so the backend runs (and is tested with a FIXTURE fake module) without it.

Connection model
* CONNECTED is reported only after a VALIDATED response: initialize() succeeded, terminal_info() says the terminal is
  connected to the trade server, account_info() is not None, and its login and server equal the configured ones
  (login / server verification). Anything else is ERROR (with the package's last_error) and the session is shut down.
* A CONNECTED state is trusted for `stale_after_seconds` (default 30 s). After that, status() re-validates with a
  ping (terminal_info + account_info) before saying CONNECTED again; there is no stale CONNECTED.
* Disconnect detection: a read that returns None, a terminal that reports connected=False, or an IPC error code
  (terminal closed / restarted) marks the session DISCONNECTED, shuts it down (releases the IPC link) and tries to
  reconnect, with exponential backoff between attempts (terminal restart handling).
* `last_successful_sync` is the time of the last validated response; `last_error` keeps code, message and time.
* Symbol mapping is configurable: config.symbol_map {"XAUUSD": "XAUUSD.m"} first, then config.symbol_suffix.
* Specs read from MT5 are labelled PROVIDER_VERIFIED with the read timestamp and the terminal / server they came from.
* One terminal link per process (the MetaTrader5 package is a process-wide singleton): the registry keeps one
  connector per configuration and shuts the previous one down when the configuration changes and at app shutdown.
"""

from __future__ import annotations

import importlib
import sys
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.modules.connectors.broker import ConnectorStatus

MT5_MODULE = "MetaTrader5"
READ_FUNCTIONS = ("initialize", "shutdown", "last_error", "version", "terminal_info", "account_info", "symbol_info",
                  "positions_get", "orders_get")
# MetaTrader5 last_error() codes that mean the IPC link to the terminal is gone (terminal closed / restarted).
IPC_ERRORS = {-10001, -10002, -10003, -10004, -10005}
CAPS = ["account_info", "symbol_spec", "positions", "pending_orders", "health"]
TRADE_MODE = {0: "DEMO", 1: "CONTEST", 2: "REAL"}


class MT5Error(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


def _default_loader() -> Any:
    if sys.platform != "win32":
        raise MT5Error("NOT_AVAILABLE", "MetaTrader 5 terminal API is Windows-only")
    try:
        return importlib.import_module(MT5_MODULE)
    except ModuleNotFoundError as exc:
        raise MT5Error("NOT_AVAILABLE", "Python package MetaTrader5 is not installed") from exc


def _d(v: Any) -> Decimal | None:
    return Decimal(str(v)) if v is not None else None


class MT5ReadConnector:
    name = "mt5"

    def __init__(self, config: dict[str, Any] | None, password: str | None, loader: Callable[[], Any] | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        self.config = config or {}
        self.password = password
        self._loader = loader or _default_loader
        self._clock = clock or (lambda: datetime.now(UTC))
        self._mod: Any = None
        self._lock = threading.RLock()
        self.state = "NOT_CONFIGURED" if not self.configured else "DISCONNECTED"
        self.validated_at: datetime | None = None
        self.last_successful_sync: datetime | None = None
        self.last_error: dict[str, Any] | None = None
        self.terminal: dict[str, Any] | None = None
        self.account_summary: dict[str, Any] | None = None
        self.reconnect_attempts = 0
        self.next_attempt_at: datetime | None = None
        self.connects = 0
        self.shutdowns = 0

    # ------------------------------------------------------------------------------------------ config
    @property
    def configured(self) -> bool:
        c = self.config
        return bool(c.get("enabled") and c.get("login") and c.get("server") and self.password)

    @property
    def stale_after(self) -> timedelta:
        return timedelta(seconds=int(self.config.get("stale_after_seconds") or 30))

    def broker_symbol(self, symbol: str) -> str:
        mapped = (self.config.get("symbol_map") or {}).get(symbol)
        if mapped:
            return str(mapped)
        return f"{symbol}{self.config.get('symbol_suffix') or ''}"

    # ------------------------------------------------------------------------------------------ lifecycle
    def _err(self, code: str, message: str) -> MT5Error:
        self.last_error = {"code": code, "message": message[:300], "at": self._clock().isoformat()}
        return MT5Error(code, message)

    def _pkg_error(self) -> tuple[int | None, str]:
        try:
            e = self._mod.last_error() if self._mod is not None else None
        except Exception:  # noqa: BLE001
            e = None
        if isinstance(e, tuple) and len(e) >= 2:
            return int(e[0]), str(e[1])
        return None, str(e)

    def shutdown(self) -> None:
        """Release the IPC link to the terminal. Safe to call more than once."""
        with self._lock:
            if self._mod is not None:
                try:
                    self._mod.shutdown()
                except Exception as exc:  # noqa: BLE001 - nothing more can be released
                    self.last_error = {"code": "SHUTDOWN_FAILED", "message": str(exc)[:300], "at": self._clock().isoformat()}
                self.shutdowns += 1
            self._mod = None
            self.validated_at = None
            if self.state == "CONNECTED":
                self.state = "DISCONNECTED"

    close = shutdown

    def __enter__(self) -> MT5ReadConnector:
        return self

    def __exit__(self, *exc: object) -> None:
        self.shutdown()

    def _validate(self) -> None:
        """terminal connected + account_info present + login/server match. Raises MT5Error otherwise."""
        mod = self._mod
        ti = mod.terminal_info()
        if ti is None:
            code, msg = self._pkg_error()
            raise self._err("IPC_ERROR" if code in IPC_ERRORS else "NO_TERMINAL_INFO", f"terminal_info() returned None: {code} {msg}")
        self.terminal = {"connected": bool(getattr(ti, "connected", False)), "build": getattr(ti, "build", None),
                         "name": getattr(ti, "name", None), "company": getattr(ti, "company", None)}
        if not getattr(ti, "connected", False):
            raise self._err("TERMINAL_NOT_CONNECTED", "the terminal is running but not connected to the trade server")
        a = mod.account_info()
        if a is None:
            code, msg = self._pkg_error()
            raise self._err("IPC_ERROR" if code in IPC_ERRORS else "NO_ACCOUNT_INFO", f"account_info() returned None: {code} {msg}")
        if str(getattr(a, "login", "")) != str(self.config["login"]):
            raise self._err("LOGIN_MISMATCH", "the terminal is logged in to a different account than configured")
        if str(getattr(a, "server", "")) != str(self.config["server"]):
            raise self._err("SERVER_MISMATCH", f"the terminal is on server {getattr(a, 'server', '?')}, not {self.config['server']}")
        now = self._clock()
        self.validated_at = self.last_successful_sync = now
        login = str(a.login)
        self.account_summary = {"login_masked": "****" + login[-3:], "server": a.server, "currency": getattr(a, "currency", None),
                                "leverage": getattr(a, "leverage", None),
                                "trade_mode": TRADE_MODE.get(int(getattr(a, "trade_mode", -1)), str(getattr(a, "trade_mode", None)))}
        self.state = "CONNECTED"
        self.reconnect_attempts, self.next_attempt_at = 0, None

    def connect(self) -> None:
        with self._lock:
            if not self.configured:
                self.state = "NOT_CONFIGURED"
                raise MT5Error("NOT_CONFIGURED", "Enable MT5 and enter login, server and password in Settings.")
            now = self._clock()
            if self.next_attempt_at is not None and now < self.next_attempt_at:
                raise MT5Error("BACKOFF", f"reconnect backoff until {self.next_attempt_at.isoformat()}"
                               + (f" (last error: {self.last_error['message']})" if self.last_error else ""))
            self.shutdown()
            try:
                mod = self._loader()
            except MT5Error as e:
                self.state = "NOT_AVAILABLE"
                raise self._err(e.code, e.message) from e
            kwargs: dict[str, Any] = {"login": int(self.config["login"]), "password": self.password,
                                      "server": self.config["server"], "timeout": int(self.config.get("timeout_ms", 10000))}
            if self.config.get("terminal_path"):
                kwargs["path"] = self.config["terminal_path"]
            self.connects += 1
            ok = False
            try:
                ok = bool(mod.initialize(**kwargs))
            except Exception as exc:  # noqa: BLE001
                self._mod = mod
                self._fail(f"initialize raised {exc}")
            self._mod = mod
            if not ok:
                code, msg = self._pkg_error()
                self._fail(f"initialize failed: {code} {msg}")
            try:
                self._validate()
            except MT5Error:
                self._fail(None)

    def _fail(self, message: str | None) -> None:
        """Record the failure, release the link, schedule the next attempt (exponential backoff, max 5 min)."""
        if message is not None:
            self._err("INITIALIZE_FAILED", message)
        self.shutdown()
        self.state = "ERROR"
        self.reconnect_attempts += 1
        delay = min(300, 2 ** min(self.reconnect_attempts, 8))
        self.next_attempt_at = self._clock() + timedelta(seconds=delay)
        err = self.last_error or {"code": "ERROR", "message": "unknown"}
        raise MT5Error(err["code"], err["message"])

    def ensure(self) -> Any:
        """A validated live link: re-validate when stale, detect disconnects, reconnect once."""
        with self._lock:
            if self._mod is not None and self.state == "CONNECTED" and self.validated_at is not None:
                if self._clock() - self.validated_at <= self.stale_after:
                    return self._mod
                try:
                    self._validate()
                    return self._mod
                except MT5Error:
                    self.shutdown()
                    self.state = "DISCONNECTED"  # disconnect detected; fall through to one reconnect attempt
            self.connect()
            return self._mod

    def _read(self, fn: str, *args: Any) -> Any:
        """One read call; None from a read that should return data is an error (disconnect if IPC)."""
        if fn not in READ_FUNCTIONS:  # explicit raise, not `assert`: must hold under `python -O` too (review N2)
            raise self._err("READ_ONLY_VIOLATION", f"{fn}() is not a read-only MT5 function; refused")
        with self._lock:
            mod = self.ensure()
            res = getattr(mod, fn)(*args)
            if res is None:
                code, msg = self._pkg_error()
                if code in IPC_ERRORS:
                    self.shutdown()
                    self.state = "DISCONNECTED"
                    raise self._err("DISCONNECTED", f"{fn}() failed: terminal link lost ({code} {msg})")
                return None
            self.last_successful_sync = self._clock()
            return res

    # ------------------------------------------------------------------------------------------ status / health
    def status(self) -> ConnectorStatus:
        if not self.configured:
            self.state = "NOT_CONFIGURED"
            return ConnectorStatus(self.name, "NOT_CONFIGURED", "Enable MT5 and enter login, server and password in Settings.", CAPS)
        try:
            self.ensure()
            srv = (self.account_summary or {}).get("server", "?")
            when = self.validated_at.isoformat() if self.validated_at else "?"
            return ConnectorStatus(self.name, "CONNECTED", f"read-only; server {srv}; validated {when}", CAPS)
        except MT5Error as e:
            st = "NOT_AVAILABLE" if e.code == "NOT_AVAILABLE" else ("DISCONNECTED" if e.code == "DISCONNECTED" else "ERROR")
            return ConnectorStatus(self.name, st, f"{e.code}: {e.message}"[:300], CAPS)

    def health(self, refresh: bool = True) -> dict[str, Any]:
        st = self.status() if refresh else None
        return {"connector": "mt5", "read_only": True, "status": st.status if st else self.state,
                "detail": st.detail if st else None, "validated_at": self.validated_at.isoformat() if self.validated_at else None,
                "last_successful_sync": self.last_successful_sync.isoformat() if self.last_successful_sync else None,
                "stale_after_seconds": int(self.stale_after.total_seconds()), "last_error": self.last_error,
                "terminal": self.terminal, "account": self.account_summary, "reconnect_attempts": self.reconnect_attempts,
                "next_attempt_at": self.next_attempt_at.isoformat() if self.next_attempt_at else None,
                "checked_at": self._clock().isoformat()}

    # ------------------------------------------------------------------------------------------ reads
    def account_info(self) -> dict[str, Any] | None:
        if not self.configured:
            return None
        a = self._read("account_info")
        if a is None:
            raise self._err("NO_ACCOUNT_INFO", "account_info() returned None")
        login = str(a.login)
        return {"login_masked": "****" + login[-3:], "server": a.server, "currency": a.currency, "balance": str(a.balance),
                "equity": str(a.equity), "margin": str(a.margin), "margin_free": str(a.margin_free),
                "margin_level": str(getattr(a, "margin_level", "")) or None, "leverage": a.leverage,
                "trade_mode": TRADE_MODE.get(a.trade_mode, str(a.trade_mode)), "company": getattr(a, "company", None),
                "as_of": self._clock().isoformat(), "provenance": "PROVIDER_VERIFIED"}

    def symbol_spec(self, symbol: str) -> dict[str, Any] | None:
        if not self.configured:
            return None
        broker_symbol = self.broker_symbol(symbol)
        si = self._read("symbol_info", broker_symbol)
        if si is None:
            return None  # not offered by this broker / not in Market Watch (this connector never changes Market Watch)
        acc = self._read("account_info")
        if acc is None:
            raise self._err("NO_ACCOUNT_INFO", "account_info() returned None")
        now = self._clock()
        return {
            "contract_size": _d(si.trade_contract_size),
            "tick_size": _d(si.trade_tick_size),
            "tick_value": _d(si.trade_tick_value),
            "min_volume": _d(si.volume_min),
            "volume_step": _d(si.volume_step),
            "max_volume": _d(si.volume_max),
            "digits": getattr(si, "digits", None),
            "account_currency": getattr(acc, "currency", None),
            # MT5 reports trade_tick_value already in the account (deposit) currency.
            "tick_value_currency": getattr(acc, "currency", None),
            "leverage": _d(getattr(acc, "leverage", None)),
            "broker_symbol": broker_symbol,
            "verification": "PROVIDER_VERIFIED",
            "provider_verified_at": now.isoformat(),
            "source": f"MT5 symbol_info({broker_symbol}) on {getattr(acc, 'server', '?')} at {now.isoformat()}",
        }

    def positions(self) -> list[dict[str, Any]]:
        if not self.configured:
            return []
        rows = self._read("positions_get")
        if rows is None:
            code, msg = self._pkg_error()
            if code not in (None, 1):  # (1, "Success") with None means "no positions" on some builds
                raise self._err("READ_FAILED", f"positions_get() failed: {code} {msg}")
            rows = ()
        return [{"ticket": str(p.ticket), "symbol": p.symbol, "side": "BUY" if p.type == 0 else "SELL", "volume": str(p.volume),
                 "entry_price": str(p.price_open), "stop_loss": str(p.sl), "take_profit": str(p.tp), "profit": str(p.profit),
                 "swap": str(getattr(p, "swap", 0)), "magic": getattr(p, "magic", None)} for p in rows]

    def pending_orders(self) -> list[dict[str, Any]]:
        if not self.configured:
            return []
        rows = self._read("orders_get")
        if rows is None:
            code, msg = self._pkg_error()
            if code not in (None, 1):
                raise self._err("READ_FAILED", f"orders_get() failed: {code} {msg}")
            rows = ()
        return [{"ticket": str(o.ticket), "symbol": o.symbol, "type": getattr(o, "type", None), "volume": str(o.volume_current),
                 "price": str(o.price_open), "stop_loss": str(getattr(o, "sl", "")), "take_profit": str(getattr(o, "tp", ""))}
                for o in rows]
