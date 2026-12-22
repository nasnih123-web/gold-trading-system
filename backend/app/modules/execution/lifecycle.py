"""Order lifecycle state machine for broker-routed orders (Increment 8, roadmap section 10).

The paper engine (app/services/trading.py) has its own simple PENDING/FILLED/CANCELLED/REJECTED states. This machine
is for orders that go through a BrokerAdapter, where the outcome of a request can be uncertain (a lost
acknowledgement, a timeout, a disconnect). Uncertainty is a first-class state: UNKNOWN.

States
    NEW               intent persisted, nothing sent yet
    SUBMITTING        about to be / being sent (persisted BEFORE the adapter is called)
    ACCEPTED          broker acknowledged a working order
    PARTIALLY_FILLED  some volume filled
    FILLED            all volume filled                                   (terminal)
    CANCEL_REQUESTED  a cancel was sent, outcome not yet known
    CANCELLED         broker confirmed the cancel                          (terminal)
    REJECTED          broker (or the owner, for a never-received order) rejected it  (terminal)
    EXPIRED           broker expired it, or it was never sent             (terminal)
    UNKNOWN           the outcome of the last request is not known; only a broker query (reconciliation) or an
                      audited owner resolution may move it on. Nothing is ever re-sent from UNKNOWN.

Every transition not listed in TRANSITIONS raises IllegalTransition. Terminal states accept only themselves
(idempotent re-report).
"""

from __future__ import annotations

from enum import StrEnum


class OrderState(StrEnum):
    NEW = "NEW"
    SUBMITTING = "SUBMITTING"
    ACCEPTED = "ACCEPTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    UNKNOWN = "UNKNOWN"


S = OrderState
TERMINAL: frozenset[OrderState] = frozenset({S.FILLED, S.CANCELLED, S.REJECTED, S.EXPIRED})
# States in which the broker may hold a live order (they must be reconciled after a disconnect / restart).
OPEN_AT_BROKER: frozenset[OrderState] = frozenset({S.SUBMITTING, S.ACCEPTED, S.PARTIALLY_FILLED, S.CANCEL_REQUESTED, S.UNKNOWN})
# States the broker can report for an order it knows.
BROKER_REPORTABLE: frozenset[OrderState] = frozenset({S.ACCEPTED, S.PARTIALLY_FILLED, S.FILLED, S.CANCELLED, S.REJECTED, S.EXPIRED})

TRANSITIONS: dict[OrderState, frozenset[OrderState]] = {
    S.NEW: frozenset({S.SUBMITTING, S.REJECTED, S.EXPIRED}),
    S.SUBMITTING: frozenset(BROKER_REPORTABLE | {S.UNKNOWN}),
    S.ACCEPTED: frozenset({S.PARTIALLY_FILLED, S.FILLED, S.CANCEL_REQUESTED, S.CANCELLED, S.EXPIRED, S.REJECTED, S.UNKNOWN}),
    S.PARTIALLY_FILLED: frozenset({S.PARTIALLY_FILLED, S.FILLED, S.CANCEL_REQUESTED, S.CANCELLED, S.EXPIRED, S.UNKNOWN}),
    S.CANCEL_REQUESTED: frozenset({S.CANCELLED, S.FILLED, S.PARTIALLY_FILLED, S.ACCEPTED, S.EXPIRED, S.UNKNOWN}),
    S.UNKNOWN: frozenset(BROKER_REPORTABLE | {S.UNKNOWN}),
    S.FILLED: frozenset({S.FILLED}),
    S.CANCELLED: frozenset({S.CANCELLED}),
    S.REJECTED: frozenset({S.REJECTED}),
    S.EXPIRED: frozenset({S.EXPIRED}),
}


class IllegalTransition(ValueError):
    def __init__(self, src: str, dst: str) -> None:
        super().__init__(f"illegal order state transition {src} -> {dst}")
        self.src, self.dst = src, dst


def can_transition(src: OrderState | str, dst: OrderState | str) -> bool:
    return OrderState(dst) in TRANSITIONS[OrderState(src)]


def transition(src: OrderState | str, dst: OrderState | str) -> OrderState:
    if not can_transition(src, dst):
        raise IllegalTransition(str(src), str(dst))
    return OrderState(dst)


def is_terminal(state: OrderState | str) -> bool:
    return OrderState(state) in TERMINAL
