"""Execution coordinator + reconciliation (Increment 8, roadmap sections 10.1 and 10.3).

Drives a BrokerAdapter with a persisted order lifecycle. In this build it is exercised only with the in-memory
SimulatorBroker (FIXTURE); there is no live adapter and nothing here is reachable from an API route that could send
a real order.

Guarantees
* Intent is persisted before any adapter call: NEW -> commit -> SUBMITTING -> commit -> adapter.submit().
* A client_order_id is sent at most once by this coordinator. A second submit with the same id returns the stored
  order (same request) or raises IDEMPOTENCY_CONFLICT (different request); it never calls the adapter again.
* Transport failures (disconnect, timeout, unclassified error) move the order to UNKNOWN. Nothing is re-sent from
  UNKNOWN; reconcile() asks the broker `order_status(client_order_id)` instead.
* Live Safety Gate in code (review finding N1): for every adapter that is not the in-memory FIXTURE SimulatorBroker
  (exact class), submit() and cancel() call `live_gate.assert_live_allowed()` before the adapter is called and before
  any intent is persisted; a refusal raises CoordinatorError("LIVE_LOCKED"). reconcile() only reads broker state.
* Fail closed: while any order is UNKNOWN / SUBMITTING, or the last reconciliation found a ledger-vs-broker mismatch
  or could not complete, new submissions are refused (FAIL_CLOSED) until reconciliation is clean or the owner resolves
  the case through an audited resolution.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models import AuditLog, BrokerOrder, User
from app.modules.execution.broker import (
    BrokerAdapter,
    BrokerError,
    BrokerOrderRequest,
    BrokerOrderStatus,
    BrokerRejected,
)
from app.modules.execution.lifecycle import OPEN_AT_BROKER, OrderState, is_terminal, transition
from app.services.settings_store import get_setting, set_setting

S = OrderState
D = Decimal
RECON_KEY = "live_reconciliation"


class CoordinatorError(Exception):
    def __init__(self, code: str, message: str, data: dict | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.data = code, message, data or {}


@dataclass
class Mismatch:
    kind: str  # STATE_CHANGED | NOT_FOUND_AT_BROKER | ORPHAN_AT_BROKER | POSITION_MISMATCH | QUERY_FAILED
    client_order_id: str | None = None
    symbol: str | None = None
    ledger: Any = None
    broker: Any = None
    detail: str = ""


@dataclass
class ReconciliationReport:
    at: datetime
    adapter: str
    account_ref: str
    checked: int = 0
    updated: list[dict] = field(default_factory=list)
    uncertain: list[str] = field(default_factory=list)  # client ids still UNKNOWN after the query
    mismatches: list[Mismatch] = field(default_factory=list)
    complete: bool = True  # False when the broker could not be queried

    @property
    def clean(self) -> bool:
        return self.complete and not self.uncertain and not any(m.kind != "STATE_CHANGED" for m in self.mismatches)

    def as_json(self) -> dict[str, Any]:
        return {"at": self.at.isoformat(), "adapter": self.adapter, "account_ref": self.account_ref, "checked": self.checked,
                "updated": self.updated, "uncertain": self.uncertain, "complete": self.complete, "clean": self.clean,
                "mismatches": [{k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(m).items()} for m in self.mismatches]}


def _sha(req: BrokerOrderRequest) -> str:
    return hashlib.sha256(json.dumps(req.as_json(), sort_keys=True).encode()).hexdigest()


class ExecutionCoordinator:
    def __init__(self, db: Session, user: User, adapter: BrokerAdapter, account_ref: str) -> None:
        self.db, self.user, self.adapter, self.account_ref = db, user, adapter, account_ref

    # ------------------------------------------------------------------ bookkeeping
    def _audit(self, action: str, row: BrokerOrder | None, **after: Any) -> None:
        self.db.add(AuditLog(user_id=self.user.id, category="TRADING", action=f"broker_order.{action}", entity_type="broker_order",
                             entity_id=row.client_order_id[:60] if row else None,
                             after={"adapter": self.adapter.name,
                                    **{k: (str(v) if isinstance(v, Decimal) else v) for k, v in after.items()}}))

    def _move(self, row: BrokerOrder, dst: OrderState, cause: str, status: BrokerOrderStatus | None = None,
              error: str | None = None) -> None:
        src = row.state
        transition(src, dst)  # raises IllegalTransition
        row.state = dst.value
        if status is not None:
            row.broker_order_id = status.broker_order_id or row.broker_order_id
            row.filled_volume = status.filled_volume
            row.avg_fill_price = status.avg_fill_price
        row.last_error = error
        row.history = [*(row.history or []), {"at": utcnow().isoformat(), "from": src, "to": dst.value, "cause": cause,
                                               **({"error": error} if error else {})}]
        row.updated_at = utcnow()
        self._audit("transition", row, from_state=src, to_state=dst.value, cause=cause, error=error)

    def _row(self, client_order_id: str) -> BrokerOrder | None:
        return self.db.scalar(select(BrokerOrder).where(BrokerOrder.user_id == self.user.id,
                                                        BrokerOrder.client_order_id == client_order_id))

    def orders(self, states: frozenset[OrderState] | None = None) -> list[BrokerOrder]:
        q = select(BrokerOrder).where(BrokerOrder.user_id == self.user.id, BrokerOrder.adapter == self.adapter.name,
                                      BrokerOrder.account_ref == self.account_ref)
        if states is not None:
            q = q.where(BrokerOrder.state.in_([s.value for s in states]))
        return list(self.db.scalars(q.order_by(BrokerOrder.created_at)))

    # ------------------------------------------------------------------ fail-closed gate
    def blocking_reasons(self) -> list[str]:
        reasons = []
        stuck = self.orders(frozenset({S.UNKNOWN, S.SUBMITTING, S.NEW}))
        if stuck:
            reasons.append(f"ORDER_STATE_UNCERTAIN: {len(stuck)} order(s) are UNKNOWN/SUBMITTING - reconcile first")
        last = get_setting(self.db, self.user, RECON_KEY, None) or {}
        mine = last.get(f"{self.adapter.name}:{self.account_ref}")
        if mine is None:
            reasons.append("NOT_RECONCILED: no reconciliation has run for this adapter/account")
        elif not mine.get("clean"):
            reasons.append("RECONCILIATION_NOT_CLEAN: the last reconciliation found a mismatch or could not complete")
        return reasons

    # ------------------------------------------------------------------ live safety gate
    def _require_live_gate(self) -> None:
        """Every adapter except the in-memory FIXTURE simulator must pass the Live Safety Gate before it is called.
        The simulator is matched by exact class, so a subclass or any other adapter is always gated."""
        from app.modules.execution.simulator import SimulatorBroker

        if type(self.adapter) is SimulatorBroker:
            return
        from app.services.live_gate import LiveLocked, assert_live_allowed

        try:
            assert_live_allowed(self.db, self.user, self.adapter)
        except LiveLocked as e:
            raise CoordinatorError("LIVE_LOCKED", str(e), {"status": e.status, "failed": e.failed}) from e

    # ------------------------------------------------------------------ submit / cancel
    def submit(self, req: BrokerOrderRequest) -> BrokerOrder:
        existing = self._row(req.client_order_id)
        if existing is not None:
            if existing.request_sha256 != _sha(req):
                raise CoordinatorError("IDEMPOTENCY_CONFLICT", "client_order_id already used for a different request")
            return existing  # never re-sent, whatever its state (UNKNOWN included)
        reasons = self.blocking_reasons()
        if reasons:
            raise CoordinatorError("FAIL_CLOSED", "new orders are refused until the order state is certain", {"reasons": reasons})
        self._require_live_gate()  # before any intent is persisted and before the adapter is called
        row = BrokerOrder(user_id=self.user.id, adapter=self.adapter.name, account_ref=self.account_ref,
                          client_order_id=req.client_order_id, symbol=req.symbol, side=req.side, order_type=req.order_type,
                          volume=req.volume, price=req.price, stop_loss=req.stop_loss, take_profit=req.take_profit,
                          request_sha256=_sha(req), state=S.NEW.value, filled_volume=D(0),
                          history=[{"at": utcnow().isoformat(), "to": "NEW", "cause": "intent"}])
        try:
            with self.db.begin_nested():
                self.db.add(row)
                self.db.flush()
        except IntegrityError:
            other = self._row(req.client_order_id)
            if other is None:
                raise
            if other.request_sha256 != _sha(req):
                raise CoordinatorError("IDEMPOTENCY_CONFLICT", "client_order_id already used for a different request") from None
            return other
        self._audit("intent", row, request=req.as_json())
        self.db.commit()
        self._move(row, S.SUBMITTING, "submit")
        self.db.commit()  # persisted before the adapter is called: recovery knows it may have been sent
        try:
            st = self.adapter.submit(req)
        except BrokerRejected as e:
            self._move(row, S.REJECTED, "broker rejected", error=f"{e.code}: {e}")
        except BrokerError as e:  # disconnect, timeout, anything unclassified: outcome unknown, fail closed
            self._move(row, S.UNKNOWN, "submit outcome unknown", error=f"{e.code}: {e}")
        except Exception as e:  # noqa: BLE001 - a bug in an adapter must not be read as "not sent"
            self._move(row, S.UNKNOWN, "submit raised", error=f"{type(e).__name__}")
        else:
            self._move(row, st.state, "broker ack", st)
        self.db.commit()
        return row

    def cancel(self, client_order_id: str) -> BrokerOrder:
        row = self._row(client_order_id)
        if row is None:
            raise CoordinatorError("NOT_FOUND", "unknown client_order_id")
        if row.state == S.UNKNOWN:
            raise CoordinatorError("FAIL_CLOSED", "order state is UNKNOWN - reconcile before cancelling")
        if is_terminal(row.state):
            return row
        self._require_live_gate()
        self._move(row, S.CANCEL_REQUESTED, "cancel")
        self.db.commit()
        try:
            st = self.adapter.cancel(client_order_id)
        except BrokerRejected as e:
            # The broker refused the cancel: ask for the real state instead of guessing.
            try:
                real = self.adapter.order_status(client_order_id)
            except BrokerError as qe:
                self._move(row, S.UNKNOWN, "cancel refused, status query failed", error=f"{qe.code}: {qe}")
            else:
                if real is None:
                    self._move(row, S.UNKNOWN, "cancel refused, order not found", error=f"{e.code}: {e}")
                else:
                    self._move(row, real.state, "cancel refused", real, error=f"{e.code}: {e}")
        except BrokerError as e:
            self._move(row, S.UNKNOWN, "cancel outcome unknown", error=f"{e.code}: {e}")
        else:
            self._move(row, st.state, "cancel ack", st)
        self.db.commit()
        return row

    # ------------------------------------------------------------------ reconciliation / recovery
    def reconcile(self) -> ReconciliationReport:
        """Re-query every order that may be open at the broker (also the recovery step after a restart), compare the
        ledger with the broker's orders and positions, and record the report. Never sends an order."""
        rep = ReconciliationReport(at=utcnow(), adapter=self.adapter.name, account_ref=self.account_ref)
        candidates = self.orders(frozenset(OPEN_AT_BROKER | {S.NEW}))
        rep.checked = len(candidates)
        for row in candidates:
            if row.state == S.NEW:
                # Crashed after persisting the intent and before SUBMITTING was committed: never sent.
                self._move(row, S.EXPIRED, "recovery: intent never sent")
                rep.updated.append({"client_order_id": row.client_order_id, "to": "EXPIRED"})
                continue
            try:
                st = self.adapter.order_status(row.client_order_id)
            except BrokerError as e:
                rep.complete = False
                if row.state != S.UNKNOWN:
                    self._move(row, S.UNKNOWN, "reconcile: status query failed", error=f"{e.code}: {e}")
                rep.uncertain.append(row.client_order_id)
                rep.mismatches.append(Mismatch("QUERY_FAILED", row.client_order_id, row.symbol, row.state, None, f"{e.code}"))
                continue
            if st is None:
                # The broker says it does not know the id. It may never have arrived - or the broker may lag. Do not
                # resend and do not guess: keep it UNKNOWN until the owner resolves it (audited).
                if row.state != S.UNKNOWN:
                    self._move(row, S.UNKNOWN, "reconcile: not found at broker")
                rep.uncertain.append(row.client_order_id)
                rep.mismatches.append(Mismatch("NOT_FOUND_AT_BROKER", row.client_order_id, row.symbol, row.state, None,
                                               "ledger has an order the broker does not report"))
                continue
            if st.state != row.state or st.filled_volume != row.filled_volume:
                before = row.state
                self._move(row, st.state, "reconcile: broker state", st)
                rep.updated.append({"client_order_id": row.client_order_id, "from": before, "to": st.state.value})
                rep.mismatches.append(Mismatch("STATE_CHANGED", row.client_order_id, row.symbol, before, st.state.value,
                                               "ledger updated from the broker"))
        known = {r.client_order_id for r in self.orders()}
        try:
            broker_open = self.adapter.open_orders()
            broker_pos = self.adapter.position_status()
        except BrokerError as e:
            rep.complete = False
            rep.mismatches.append(Mismatch("QUERY_FAILED", None, None, None, None, f"{e.code}: orders/positions not read"))
        else:
            for o in broker_open:
                if o.client_order_id not in known:
                    rep.mismatches.append(Mismatch("ORPHAN_AT_BROKER", o.client_order_id, None, None, o.state.value,
                                                   "broker holds a working order the ledger does not know"))
            ledger_net: dict[tuple[str, str], Decimal] = {}
            for r in self.orders(frozenset({S.FILLED, S.PARTIALLY_FILLED, S.CANCELLED})):
                if r.filled_volume:
                    ledger_net[(r.symbol, r.side)] = ledger_net.get((r.symbol, r.side), D(0)) + r.filled_volume
            broker_net = {(p.symbol, p.side): p.volume for p in broker_pos}
            for key in sorted(set(ledger_net) | set(broker_net)):
                lv, bv = ledger_net.get(key, D(0)), broker_net.get(key, D(0))
                if lv != bv:
                    rep.mismatches.append(Mismatch("POSITION_MISMATCH", None, key[0], f"{key[1]} {lv}", f"{key[1]} {bv}",
                                                   "net filled volume in the ledger differs from the broker position"))
        allrep = dict(get_setting(self.db, self.user, RECON_KEY, None) or {})
        allrep[f"{self.adapter.name}:{self.account_ref}"] = rep.as_json()
        set_setting(self.db, self.user, RECON_KEY, allrep, audit=False)
        self.db.add(AuditLog(user_id=self.user.id, category="TRADING", action="broker.reconcile", entity_type="adapter",
                             entity_id=self.adapter.name, after={"clean": rep.clean, "complete": rep.complete,
                                                                 "uncertain": len(rep.uncertain), "mismatches": len(rep.mismatches)}))
        self.db.commit()
        return rep

    def resolve_unknown(self, client_order_id: str, resolution: str, actor: User, reason: str) -> BrokerOrder:
        """Owner's audited decision for an order the broker does not report (e.g. confirmed with the broker's support
        that it never arrived). Only NOT-found orders can be resolved this way; it never sends anything."""
        row = self._row(client_order_id)
        if row is None or row.state != S.UNKNOWN:
            raise CoordinatorError("NOT_UNKNOWN", "only an UNKNOWN order can be resolved")
        if resolution != "REJECTED":
            raise CoordinatorError("BAD_RESOLUTION", "the only owner resolution is REJECTED (confirmed never received)")
        if not reason.strip():
            raise CoordinatorError("REASON_REQUIRED", "a reason is required")
        try:
            st = self.adapter.order_status(client_order_id)
        except BrokerError as e:
            raise CoordinatorError("FAIL_CLOSED", f"broker not reachable ({e.code}); cannot confirm") from e
        if st is not None:
            raise CoordinatorError("BROKER_KNOWS_ORDER", "the broker reports this order - reconcile instead")
        # UNKNOWN -> REJECTED is not a broker-free transition in the machine; record it explicitly as owner-resolved.
        src = row.state
        row.state = S.REJECTED.value
        row.last_error = f"OWNER_RESOLVED: {reason[:200]}"
        row.history = [*(row.history or []), {"at": utcnow().isoformat(), "from": src, "to": "REJECTED",
                                               "cause": "owner resolution", "actor": str(actor.id)}]
        self._audit("owner_resolved", row, from_state=src, to_state="REJECTED", reason=reason[:200], actor=str(actor.id))
        self.db.commit()
        return row
