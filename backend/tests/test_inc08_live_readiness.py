"""Increment 8: broker adapter contract, order lifecycle (incl. UNKNOWN), reconciliation on the SIMULATOR (FIXTURE),
Live Safety Gate + owner approval workflow, env-flag bypass resistance, append-only audit.

Every broker interaction here is with app.modules.execution.simulator.SimulatorBroker - an in-memory FIXTURE, not a
broker and not a demo account. No real order can be produced by anything in this file.
"""

from __future__ import annotations

import ast
import pathlib
from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base, utcnow
from app.models import AuditLog, BrokerOrder, ContractSpec, LiveApproval, MarketProviderState, RiskConfiguration, User
from app.modules.audit.guard import AuditLogImmutable
from app.modules.connectors import registry
from app.modules.connectors.broker import ConnectorStatus, NotConfiguredBroker
from app.modules.execution import lifecycle as LC
from app.modules.execution.broker import BrokerCredentials, BrokerOrderRequest
from app.modules.execution.coordinator import CoordinatorError, ExecutionCoordinator
from app.modules.execution.lifecycle import OrderState as S
from app.modules.execution.simulator import SimulatorBroker
from app.services import live_gate as G
from app.services.settings_store import set_setting
from tests.test_phase1_api import H

D = Decimal
APP = pathlib.Path(__file__).resolve().parents[1] / "app"
PX = D("2000.00")  # FIXTURE fill price, not a market price


@pytest.fixture
def maker():  # type: ignore[no-untyped-def]
    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db(maker):  # type: ignore[no-untyped-def]
    with maker() as s:
        yield s


@pytest.fixture
def user(db):  # type: ignore[no-untyped-def]
    u = User(email="owner@local.gts", display_name="Owner", locale="fa")
    db.add(u)
    db.commit()
    return u


def sim(fill: Decimal | None = PX) -> SimulatorBroker:
    b = SimulatorBroker(fill_price=fill)
    b.connect()
    b.authenticate(BrokerCredentials("SIM", "Simulator", "mt5_password"))
    return b


def req(cid: str, otype: str = "MARKET", vol: str = "0.10", price: str | None = None) -> BrokerOrderRequest:
    return BrokerOrderRequest(cid, "XAUUSD", "BUY", otype, D(vol), D(price) if price else None, D("1990"), None)


def coord(db, user, b) -> ExecutionCoordinator:  # type: ignore[no-untyped-def]
    c = ExecutionCoordinator(db, user, b, "SIM-0001")
    c.reconcile()  # a clean first reconciliation (nothing open)
    return c


# ---------------------------------------------------------------------------------------------- lifecycle
def test_lifecycle_state_machine() -> None:
    assert LC.can_transition(S.NEW, S.SUBMITTING)
    assert LC.can_transition(S.SUBMITTING, S.UNKNOWN)
    assert LC.can_transition(S.UNKNOWN, S.FILLED)
    for dst in (S.SUBMITTING, S.NEW, S.CANCEL_REQUESTED):  # nothing is re-sent / cancelled from UNKNOWN
        assert not LC.can_transition(S.UNKNOWN, dst)
    for t in LC.TERMINAL:
        assert LC.is_terminal(t)
        assert LC.TRANSITIONS[t] == frozenset({t})
    with pytest.raises(LC.IllegalTransition):
        LC.transition(S.FILLED, S.CANCELLED)
    with pytest.raises(LC.IllegalTransition):
        LC.transition(S.NEW, S.FILLED)  # must pass through SUBMITTING (persisted before sending)
    assert set(LC.TRANSITIONS) == set(S)


# ---------------------------------------------------------------------------------------------- coordinator
def test_submit_fill_and_idempotent_replay(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    o = c.submit(req("c-1"))
    assert o.state == "FILLED" and o.filled_volume == D("0.10") and o.avg_fill_price == PX
    assert [h["to"] for h in o.history] == ["NEW", "SUBMITTING", "FILLED"]
    again = c.submit(req("c-1"))
    assert again.id == o.id and b.receipts["c-1"] == 1
    with pytest.raises(CoordinatorError) as e:
        c.submit(req("c-1", vol="0.20"))
    assert e.value.code == "IDEMPOTENCY_CONFLICT"
    assert b.receipts["c-1"] == 1


def test_lost_ack_goes_unknown_never_resends_and_reconciles(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    b.fail_next_submit = "after_receipt"
    o = c.submit(req("c-lost"))
    assert o.state == "UNKNOWN" and "DISCONNECTED" in (o.last_error or "")
    assert c.submit(req("c-lost")).state == "UNKNOWN"  # replay returns the stored row ...
    assert b.receipts["c-lost"] == 1  # ... and nothing was sent again
    with pytest.raises(CoordinatorError) as e:
        c.submit(req("c-new"))
    assert e.value.code == "FAIL_CLOSED" and any("UNCERTAIN" in r for r in e.value.data["reasons"])
    rep = c.reconcile()  # link still down: query fails -> stays UNKNOWN, incomplete, fail closed
    assert not rep.complete and not rep.clean and "c-lost" in rep.uncertain
    b.reconnect()
    rep = c.reconcile()
    assert rep.clean and rep.updated == [{"client_order_id": "c-lost", "from": "UNKNOWN", "to": "FILLED"}]
    assert c._row("c-lost").state == "FILLED"
    assert c.submit(req("c-new")).state == "FILLED"
    assert b.receipts["c-lost"] == 1


def test_timeout_is_unknown_then_reconciled(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    b.fail_next_submit = "timeout"
    assert c.submit(req("c-t")).state == "UNKNOWN"
    assert c.reconcile().clean
    assert c._row("c-t").state == "FILLED"


def test_never_received_stays_unknown_until_owner_resolution(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    b.fail_next_submit = "before_receipt"
    assert c.submit(req("c-gone")).state == "UNKNOWN"
    b.reconnect()
    rep = c.reconcile()
    assert not rep.clean and [m.kind for m in rep.mismatches] == ["NOT_FOUND_AT_BROKER"]
    assert c._row("c-gone").state == "UNKNOWN" and b.receipts["c-gone"] == 0  # not resent by reconciliation
    assert c.blocking_reasons()
    with pytest.raises(CoordinatorError):
        c.resolve_unknown("c-gone", "FILLED", user, "x")
    with pytest.raises(CoordinatorError):
        c.resolve_unknown("c-gone", "REJECTED", user, " ")
    row = c.resolve_unknown("c-gone", "REJECTED", user, "broker support confirmed it never arrived")
    assert row.state == "REJECTED" and row.history[-1]["cause"] == "owner resolution"
    assert c.reconcile().clean and not c.blocking_reasons()
    assert db.scalar(select(AuditLog).where(AuditLog.action == "broker_order.owner_resolved")) is not None


def test_rejection_is_terminal_and_not_blocking(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    b.fail_next_submit = "reject"
    assert c.submit(req("c-r")).state == "REJECTED"
    assert not c.blocking_reasons()
    assert sim(fill=None) is not None
    b.fill_price = None
    assert c.submit(req("c-noprice")).state == "REJECTED"


def test_cancel_flow_and_lost_cancel_ack(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    assert c.submit(req("l-1", "LIMIT", price="1950")).state == "ACCEPTED"
    assert c.cancel("l-1").state == "CANCELLED"
    assert c.submit(req("l-2", "LIMIT", price="1950")).state == "ACCEPTED"
    b.fail_next_cancel = "after_receipt"
    assert c.cancel("l-2").state == "UNKNOWN"
    with pytest.raises(CoordinatorError):
        c.cancel("l-2")  # UNKNOWN: reconcile first
    b.reconnect()
    assert c.reconcile().clean and c._row("l-2").state == "CANCELLED"
    assert c.submit(req("l-3", "LIMIT", price="1950")).state == "ACCEPTED"
    b.fill_working("l-3", D("1950"))  # filled at the broker before the cancel arrives
    assert c.cancel("l-3").state == "FILLED"


def test_reconcile_reports_orphans_and_position_mismatch(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    c.submit(req("p-1"))
    b.inject_external_order("ext-1")
    b.inject_position("XAUUSD", "BUY", D("0.05"))
    rep = c.reconcile()
    kinds = sorted(m.kind for m in rep.mismatches)
    assert kinds == ["ORPHAN_AT_BROKER", "POSITION_MISMATCH"] and not rep.clean
    with pytest.raises(CoordinatorError) as e:
        c.submit(req("p-2"))
    assert any("RECONCILIATION_NOT_CLEAN" in r for r in e.value.data["reasons"])


def test_query_failure_fails_closed(db, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    c = coord(db, user, b)
    assert c.submit(req("q-1", "LIMIT", price="1900")).state == "ACCEPTED"
    b.fail_queries = True
    rep = c.reconcile()
    assert not rep.complete and not rep.clean and c._row("q-1").state == "UNKNOWN"
    with pytest.raises(CoordinatorError):
        c.submit(req("q-2"))


def test_restart_recovery_from_persisted_state(maker, user) -> None:  # type: ignore[no-untyped-def]
    b = sim()
    with maker() as s1:
        c1 = coord(s1, s1.get(User, user.id), b)
        b.fail_next_submit = "after_receipt"
        c1.submit(req("r-1"))
        # crash between persisting the intent and SUBMITTING: a NEW row is left behind
        s1.add(BrokerOrder(user_id=user.id, adapter="simulator", account_ref="SIM-0001", client_order_id="r-2", symbol="XAUUSD",
                           side="BUY", order_type="MARKET", volume=D("0.1"), request_sha256="x" * 64, state="NEW", history=[]))
        s1.commit()
    b.reconnect()  # "process restart": new session, new coordinator, same simulated broker
    with maker() as s2:
        c2 = ExecutionCoordinator(s2, s2.get(User, user.id), b, "SIM-0001")
        assert c2.blocking_reasons()
        rep = c2.reconcile()
        assert c2._row("r-1").state == "FILLED" and c2._row("r-2").state == "EXPIRED"
        assert rep.clean and b.receipts["r-1"] == 1 and b.receipts["r-2"] == 0


def test_client_order_id_unique_per_user_in_database(db, user) -> None:  # type: ignore[no-untyped-def]
    kw = dict(user_id=user.id, adapter="simulator", account_ref="A", client_order_id="dup", symbol="XAUUSD", side="BUY",
              order_type="MARKET", volume=D("1"), request_sha256="y" * 64, state="NEW", history=[])
    db.add(BrokerOrder(**kw))
    db.commit()
    db.add(BrokerOrder(**kw))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    other = User(email="other@example.com", display_name="O")
    db.add(other)
    db.commit()
    db.add(BrokerOrder(**(kw | {"user_id": other.id})))  # another tenant may use the same id
    db.commit()


# ---------------------------------------------------------------------------------------------- live safety gate
def test_gate_default_is_closed_with_live_adapter_not_included(db, user) -> None:  # type: ignore[no-untyped-def]
    assert G.REAL_ADAPTERS == ()
    res = G.evaluate(db, user, sim())
    assert res["status"] == "LIVE_ADAPTER_NOT_INCLUDED" and res["allowed"] is False
    ids = [c["id"] for c in res["checks"]]
    assert ids == ["owner_approval", "broker_verified", "account_verified", "provider_verified", "specs_verified", "risk_policy",
                   "live_reconciliation", "emergency_stop", "idempotency", "order_state_recovery", "audit_trail",
                   "secure_secrets", "explicit_live_mode", "live_adapter"]
    assert "live_adapter" in res["failed"] and "owner_approval" in res["failed"]
    with pytest.raises(G.LiveLocked) as e:
        G.assert_live_allowed(db, user, sim())
    assert e.value.status == "LIVE_ADAPTER_NOT_INCLUDED"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "live.gate_refused")) is not None


class _ConnectedBroker(NotConfiguredBroker):
    name = "fixture-broker"

    def status(self) -> ConnectorStatus:
        return ConnectorStatus(self.name, "CONNECTED", "FIXTURE read-only connector")


def _satisfy_everything_but_the_adapter(db, user, monkeypatch):  # type: ignore[no-untyped-def]
    registry.set_broker_override(_ConnectedBroker())
    monkeypatch.setattr(G.secrets, "_backend", lambda: "keyring")
    monkeypatch.setattr(G.secrets, "stored_in_keychain", lambda name, uk: True)
    now = utcnow()
    db.add(RiskConfiguration(user_id=user.id, risk_per_trade=D("1"), daily_loss_limit=D("2"), weekly_loss_limit=D("4"),
                             maximum_drawdown=D("10"), aggregate_risk_limit=D("3"), maximum_positions=3, quote_max_age_seconds=60,
                             require_stop_loss=True, enabled=True, confirmed_by_owner_at=now))
    db.add(ContractSpec(user_id=user.id, symbol="XAUUSD", profile="default", contract_size=D("100"), tick_size=D("0.01"),
                        tick_value=D("1"), min_volume=D("0.01"), volume_step=D("0.01"), max_volume=D("50"), account_currency="USD",
                        verification="USER_VERIFIED", source="FIXTURE broker sheet"))
    db.add(MarketProviderState(user_id=user.id, provider_id="fixture", health={"status": "CONNECTED"}))
    set_setting(db, user, "mt5", {"enabled": True, "login": "5012345", "server": "Fixture-Demo"})
    set_setting(db, user, "live_trading_enabled", True)
    db.commit()
    a = G.request_approval(db, user, user.id, "Fixture Broker", "5012345", ["XAUUSD"], None)
    G.approve(db, user, user, "owner", a.id, "I APPROVE LIVE TRADING ON 5012345")
    b = sim()
    c = ExecutionCoordinator(db, user, b, "5012345")
    c.reconcile()
    return a, b


def test_gate_stays_closed_when_everything_but_the_adapter_passes(db, user, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    try:
        a, b = _satisfy_everything_but_the_adapter(db, user, monkeypatch)
        res = G.evaluate(db, user, b)
        assert res["failed"] == ["live_adapter"], res["checks"]
        assert res["allowed"] is False and res["status"] == "LIVE_ADAPTER_NOT_INCLUDED"
        b.live_capable = True  # instance attribute: the class check ignores it
        assert G.evaluate(db, user, b)["failed"] == ["live_adapter"]
        monkeypatch.setattr(G, "REAL_ADAPTERS", (SimulatorBroker,))  # even listed, the simulator class is not live-capable
        res = G.evaluate(db, user, b)
        assert res["failed"] == ["live_adapter"] and res["status"] == "LOCKED"
        with pytest.raises(G.LiveLocked):
            G.assert_live_allowed(db, user, b)
        # approval invalidated by a later risk-policy change, and revocable
        monkeypatch.setattr(G, "REAL_ADAPTERS", ())
        risk = db.scalar(select(RiskConfiguration))
        risk.confirmed_by_owner_at = utcnow() + timedelta(seconds=5)
        db.commit()
        assert "owner_approval" in G.evaluate(db, user, b)["failed"]
        G.revoke(db, user, user, a.id, "test")
        assert db.get(LiveApproval, a.id).status == "REVOKED"
        assert G.active_approval(db, user) is None
    finally:
        registry.set_broker_override(None)


@pytest.mark.parametrize("var", ["GTS_LIVE_MODE", "GTS_LIVE_TRADING_ENABLED", "GTS_FORCE_LIVE", "GTS_LIVE_GATE_BYPASS",
                                 "GTS_SKIP_SAFETY_GATE", "GTS_LIVE", "LIVE_TRADING", "TRADING_ENABLED"])
def test_environment_flags_cannot_open_the_gate(db, user, monkeypatch, var) -> None:  # type: ignore[no-untyped-def]
    before = G.evaluate(db, user, sim())
    monkeypatch.setenv(var, "true")
    after = G.evaluate(db, user, sim())
    assert after["allowed"] is False and after["status"] == "LIVE_ADAPTER_NOT_INCLUDED"
    assert after["failed"] == before["failed"]


def test_gts_trading_enabled_is_refused_at_startup(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.core.config import Settings

    for v in ("true", "1", "yes", "on"):
        monkeypatch.setenv("GTS_TRADING_ENABLED", v)
        with pytest.raises(ValidationError):
            Settings()


def test_gate_and_coordinator_read_no_environment() -> None:
    for rel in ("services/live_gate.py", "modules/execution/coordinator.py", "modules/execution/lifecycle.py",
                "modules/execution/broker.py"):
        tree = ast.parse((APP / rel).read_text(encoding="utf-8"))
        names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        assert not names & {"environ", "getenv", "get_settings"}, rel


def test_no_api_route_can_reach_a_broker_adapter() -> None:
    for p in (APP / "api").rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        for forbidden in ("ExecutionCoordinator", "SimulatorBroker", ".submit(", "order_send"):
            assert forbidden not in src, (p, forbidden)


# ---------------------------------------------------------------------------------------------- approval API
def test_approval_workflow_api(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    g = c.get("/api/v1/live/gate", headers=H).json()
    assert g["status"] == "LIVE_ADAPTER_NOT_INCLUDED" and g["allowed"] is False and g["real_adapters"] == []
    st = c.get("/api/v1/execution/status", headers=H).json()
    assert st["live"]["gate"]["status"] == "LIVE_ADAPTER_NOT_INCLUDED"
    r = c.post("/api/v1/live/approvals", json={"broker": "Fixture", "account_ref": "5012345", "symbols": ["XAUUSD"]}, headers=H)
    assert r.status_code == 201 and r.json()["status"] == "PENDING"
    aid = r.json()["id"]
    assert r.json()["phrase"] == "I APPROVE LIVE TRADING ON 5012345"
    assert c.post(f"/api/v1/live/approvals/{aid}/approve", json={"phrase": "yes"}, headers=H).status_code == 422
    r = c.post(f"/api/v1/live/approvals/{aid}/approve", json={"phrase": "I APPROVE LIVE TRADING ON 5012345"}, headers=H)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "RISK_NOT_CONFIRMED"
    with sessionmaker(bind=c.engine)() as s:
        owner = s.scalar(select(User))
        s.add(RiskConfiguration(user_id=owner.id, confirmed_by_owner_at=utcnow()))
        s.commit()
    r = c.post(f"/api/v1/live/approvals/{aid}/approve", json={"phrase": "I APPROVE LIVE TRADING ON 5012345"}, headers=H)
    assert r.status_code == 200 and r.json()["status"] == "APPROVED" and r.json()["expires_at"]
    g = c.get("/api/v1/live/gate", headers=H).json()
    assert next(x for x in g["checks"] if x["id"] == "owner_approval")["ok"] is True
    assert g["allowed"] is False  # approval alone opens nothing
    r = c.post(f"/api/v1/live/approvals/{aid}/revoke", json={"reason": "changed my mind"}, headers=H)
    assert r.json()["status"] == "REVOKED"
    assert c.post(f"/api/v1/live/approvals/{aid}/approve", json={"phrase": "I APPROVE LIVE TRADING ON 5012345"},
                  headers=H).json()["detail"]["code"] == "NOT_PENDING"
    actions = [a["action"] for a in c.get("/api/v1/audit?category=SECURITY", headers=H).json()]
    for a in ("live.approval_requested", "live.approval_granted", "live.approval_revoked"):
        assert a in actions
    assert c.get("/api/v1/live/orders", headers=H).json() == []


def test_only_the_owner_role_can_approve(db, user) -> None:  # type: ignore[no-untyped-def]
    a = G.request_approval(db, user, user.id, "Fixture", "1", ["XAUUSD"], None)
    with pytest.raises(G.ApprovalError) as e:
        G.approve(db, user, user, "admin", a.id, "I APPROVE LIVE TRADING ON 1")
    assert e.value.http == 403


# ---------------------------------------------------------------------------------------------- audit append-only (ORM layer)
def test_audit_log_is_append_only_in_the_orm(db, user) -> None:  # type: ignore[no-untyped-def]
    row = AuditLog(user_id=user.id, category="SECURITY", action="x")
    db.add(row)
    db.commit()
    row.action = "tampered"
    with pytest.raises(AuditLogImmutable):
        db.commit()
    db.rollback()
    db.delete(db.get(AuditLog, row.id))
    with pytest.raises(AuditLogImmutable):
        db.commit()
    db.rollback()
    with pytest.raises(AuditLogImmutable):
        db.execute(update(AuditLog).values(action="bulk"))
    assert db.get(AuditLog, row.id).action == "x"


# ---------------------------------------------------------------------------------------------- PostgreSQL
@pytest.mark.postgres
def test_postgres_coordinator_recovery_and_unique_client_id(pg_client) -> None:  # type: ignore[no-untyped-def]
    pg = sessionmaker(bind=pg_client.engine, expire_on_commit=False)
    with pg() as s:
        u = User(email="owner@local.gts", display_name="Owner")
        s.add(u)
        s.commit()
        b = sim()
        c = coord(s, u, b)
        b.fail_next_submit = "after_receipt"
        assert c.submit(req("pg-1")).state == "UNKNOWN"
    b.reconnect()
    with pg() as s2:
        u2 = s2.scalar(select(User))
        c2 = ExecutionCoordinator(s2, u2, b, "SIM-0001")
        assert c2.reconcile().clean and c2._row("pg-1").state == "FILLED" and b.receipts["pg-1"] == 1
        s2.add(BrokerOrder(user_id=u2.id, adapter="simulator", account_ref="SIM-0001", client_order_id="pg-1", symbol="XAUUSD",
                           side="BUY", order_type="MARKET", volume=D("1"), request_sha256="z" * 64, state="NEW", history=[]))
        with pytest.raises(IntegrityError):
            s2.commit()
        s2.rollback()
        assert G.evaluate(s2, u2, b)["status"] == "LIVE_ADAPTER_NOT_INCLUDED"


# ---------------------------------------------------------------------------------------------- review N1: gate in code
class _RecordingAdapter(SimulatorBroker):
    """Not the FIXTURE simulator class itself (a subclass stands in for any future broker adapter): it must be gated."""

    name = "recording"

    def __init__(self) -> None:
        super().__init__(fill_price=PX)
        self.calls: list[str] = []

    def submit(self, r):  # type: ignore[no-untyped-def]
        self.calls.append("submit")
        return super().submit(r)

    def cancel(self, cid):  # type: ignore[no-untyped-def]
        self.calls.append("cancel")
        return super().cancel(cid)


def test_coordinator_calls_live_gate_before_any_non_simulator_adapter_call(db, user) -> None:  # type: ignore[no-untyped-def]
    b = _RecordingAdapter()
    b.connect()
    b.authenticate(BrokerCredentials("SIM", "Simulator", "mt5_password"))
    c = ExecutionCoordinator(db, user, b, "SIM-0001")
    c.reconcile()  # read-only: allowed
    with pytest.raises(CoordinatorError) as ei:
        c.submit(req("gate-1"))
    assert ei.value.code == "LIVE_LOCKED" and "live_adapter" in ei.value.data["failed"]
    assert ei.value.data["status"] == "LIVE_ADAPTER_NOT_INCLUDED"
    assert b.calls == [] and b.receipts == {}  # the adapter was never called
    assert db.scalars(select(BrokerOrder)).all() == []  # no intent persisted, so nothing is left NEW/UNKNOWN
    assert db.scalars(select(AuditLog).where(AuditLog.action == "live.gate_refused")).first() is not None


def test_coordinator_gate_also_guards_cancel(db, user) -> None:  # type: ignore[no-untyped-def]
    s = sim(fill=None)  # resting order on the FIXTURE simulator (ungated)
    c = coord(db, user, s)
    c.submit(req("gate-c1", otype="LIMIT", price="1900"))
    b = _RecordingAdapter()
    b.connect()
    b.authenticate(BrokerCredentials("SIM", "Simulator", "mt5_password"))
    c2 = ExecutionCoordinator(db, user, b, "SIM-0001")
    with pytest.raises(CoordinatorError) as ei:
        c2.cancel("gate-c1")
    assert ei.value.code == "LIVE_LOCKED" and b.calls == []


def test_exact_simulator_class_is_the_only_ungated_adapter(db, user) -> None:  # type: ignore[no-untyped-def]
    c = coord(db, user, sim())
    assert c.submit(req("gate-sim")).state == S.FILLED.value
