"""Interface for the execution module. The order-routing contract lives in app/modules/execution/broker.py
(Increment 8). The only implementation in this build is the in-memory SimulatorBroker (FIXTURE); no live adapter."""

from __future__ import annotations

from app.modules.execution.broker import BrokerAdapter

__all__ = ["BrokerAdapter"]
