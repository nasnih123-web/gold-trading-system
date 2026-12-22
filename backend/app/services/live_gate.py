"""Live Safety Gate + owner approval workflow (Increment 8, roadmap section 10.2).

The gate answers one question: may this user route a real order right now? It evaluates every condition of the
roadmap and returns each with its own result. ALL must pass. In this build the answer is always NO, because
`REAL_ADAPTERS` is empty: the status is LIVE_ADAPTER_NOT_INCLUDED.

Bypass resistance
* This module reads no environment variable and no process-wide flag. Its inputs are the database (approval, risk
  policy, specs, reconciliation, emergency state, explicit live mode), the broker connector status, the secret-store
  backend and the module-level REAL_ADAPTERS tuple. `GTS_TRADING_ENABLED=true` is refused by Settings at start-up.
* An adapter is eligible only if its class is in REAL_ADAPTERS AND `live_capable` is True. The SimulatorBroker is
  neither. Monkeypatching an instance attribute does not change the class check.
* `assert_live_allowed()` is the single entry point a future live path must call; it raises LiveLocked on any failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import secrets
from app.database.base import utcnow
from app.models import AuditLog, BrokerOrder, ContractSpec, LiveApproval, MarketProviderState, RiskConfiguration, User
from app.modules.audit import guard as audit_guard
from app.modules.execution.broker import BrokerAdapter
from app.modules.execution.lifecycle import OrderState
from app.services.settings_store import get_setting

# Classes of broker-specific live adapters shipped in this build. EMPTY: no broker has been chosen by the owner.
REAL_ADAPTERS: tuple[type[BrokerAdapter], ...] = ()

APPROVAL_DAYS = 30
RECONCILIATION_MAX_AGE = timedelta(minutes=5)
APPROVAL_PHRASE = "I APPROVE LIVE TRADING ON {account}"
REQUIRED_RISK_FIELDS = ("risk_per_trade", "daily_loss_limit", "weekly_loss_limit", "maximum_drawdown", "aggregate_risk_limit",
                        "maximum_positions", "quote_max_age_seconds")
SENSITIVE_SPEC_FIELDS = ("contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume", "account_currency")


class LiveLocked(Exception):
    def __init__(self, status: str, failed: list[str]) -> None:
        super().__init__(f"{status}: " + "; ".join(failed))
        self.status, self.failed = status, failed


class ApprovalError(Exception):
    def __init__(self, code: str, message: str, http: int = 409) -> None:
        super().__init__(message)
        self.code, self.message, self.http = code, message, http


@dataclass
class Check:
    id: str
    ok: bool
    detail: str

    def as_json(self) -> dict[str, Any]:
        return {"id": self.id, "ok": self.ok, "detail": self.detail}


def _aware(dt):  # type: ignore[no-untyped-def]
    from datetime import UTC

    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=UTC)


def active_approval(db: Session, user: User) -> LiveApproval | None:
    now = utcnow()
    for a in db.scalars(select(LiveApproval).where(LiveApproval.user_id == user.id, LiveApproval.status == "APPROVED")
                        .order_by(LiveApproval.approved_at.desc())):
        if a.revoked_at is None and a.expires_at is not None and _aware(a.expires_at) > now:
            return a
    return None


def adapter_eligible(adapter: BrokerAdapter | None) -> bool:
    return adapter is not None and type(adapter) in REAL_ADAPTERS and type(adapter).live_capable is True


def evaluate(db: Session, user: User, adapter: BrokerAdapter | None = None) -> dict[str, Any]:
    from app.modules.connectors.registry import broker_for
    from app.services.trading import emergency_state

    checks: list[Check] = []
    appr = active_approval(db, user)
    risk = db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user.id, RiskConfiguration.account_id.is_(None)))

    # 1 owner approval (explicit, audited, revocable, expires, invalidated by a later risk change)
    if appr is None:
        checks.append(Check("owner_approval", False, "no active owner approval (request one, then approve it with the typed phrase)"))
    elif risk is None or risk.confirmed_by_owner_at is None or _aware(appr.risk_confirmed_at) != _aware(risk.confirmed_by_owner_at):
        checks.append(Check("owner_approval", False, "risk policy changed after the approval - approve again"))
    else:
        checks.append(Check("owner_approval", True, f"approved for {appr.broker} / {appr.account_ref} until {appr.expires_at}"))

    # 2-3 broker + account verification (read-only connector must be CONNECTED and on the approved account)
    st = broker_for(db, user).status()
    checks.append(Check("broker_verified", st.status == "CONNECTED", f"broker connector {st.status}"))
    mt5 = get_setting(db, user, "mt5", None) or {}
    acct = str(mt5.get("login") or "")
    acct_ok = bool(appr and acct and st.status == "CONNECTED" and appr.account_ref == acct)
    checks.append(Check("account_verified", acct_ok, "connected account matches the approved account" if acct_ok
                        else "connected account is missing or differs from the approved account"))

    # 4 market-data provider verification (a configured provider with a healthy persisted state)
    prov = [p for p in db.scalars(select(MarketProviderState).where(MarketProviderState.user_id == user.id))
            if str((p.health or {}).get("status", "")).upper() in ("CONNECTED", "OK", "HEALTHY")]
    checks.append(Check("provider_verified", bool(prov), f"{len(prov)} healthy market-data provider(s)" if prov
                        else "no configured, healthy market-data provider (owner decision pending)"))

    # 5 sensitive specs USER_VERIFIED or PROVIDER_VERIFIED for every approved symbol
    syms = list(appr.symbols or []) if appr else []
    bad = []
    for sym in syms:
        spec = db.scalar(select(ContractSpec).where(ContractSpec.user_id == user.id, ContractSpec.symbol == sym)
                         .order_by(ContractSpec.updated_at.desc()))
        if spec is None or spec.verification not in ("USER_VERIFIED", "PROVIDER_VERIFIED") or any(
                getattr(spec, f) in (None, "") for f in SENSITIVE_SPEC_FIELDS):
            bad.append(sym)
    checks.append(Check("specs_verified", bool(syms) and not bad,
                        "no approved symbols" if not syms else (f"unverified or incomplete specs: {', '.join(bad)}" if bad
                                                                 else "all approved symbols verified")))

    # 6 complete, enabled, owner-confirmed risk policy
    missing = [f for f in REQUIRED_RISK_FIELDS if risk is None or getattr(risk, f) is None]
    risk_ok = risk is not None and not missing and risk.enabled and risk.require_stop_loss and risk.confirmed_by_owner_at is not None
    checks.append(Check("risk_policy", risk_ok, "complete and confirmed" if risk_ok else
                        f"incomplete: missing {', '.join(missing) or '-'}; enabled={bool(risk and risk.enabled)}; "
                        f"stop loss required={bool(risk and risk.require_stop_loss)}; "
                        f"confirmed={bool(risk and risk.confirmed_by_owner_at)}"))

    # 7 live reconciliation: a clean, recent reconciliation for the approved account
    recs = get_setting(db, user, "live_reconciliation", None) or {}
    rec = next((v for k, v in recs.items() if appr and k.endswith(":" + appr.account_ref)), None)
    from datetime import datetime

    fresh = bool(rec and rec.get("clean") and utcnow() - datetime.fromisoformat(rec["at"]) <= RECONCILIATION_MAX_AGE)
    checks.append(Check("live_reconciliation", fresh, "clean reconciliation within 5 minutes" if fresh
                        else "no clean reconciliation of the approved account in the last 5 minutes"))

    # 8 emergency stop available and not engaged
    em = emergency_state(db, user)
    checks.append(Check("emergency_stop", not em.get("stop_new_trades"), "emergency stop engaged" if em.get("stop_new_trades")
                        else "emergency stop available, not engaged"))

    # 9 idempotency enforced by the database (unique client order id per user)
    uqs = {u["name"] for u in sa_inspect(db.get_bind()).get_unique_constraints("broker_orders")}
    idem = "uq_broker_orders_user_client_id" in uqs
    checks.append(Check("idempotency", idem, "unique (user, client_order_id) constraint present" if idem else "constraint missing"))

    # 10 order state recovery: nothing uncertain
    uncertain = [OrderState.UNKNOWN.value, OrderState.SUBMITTING.value, OrderState.NEW.value]
    stuck = db.scalars(select(BrokerOrder.client_order_id).where(BrokerOrder.user_id == user.id,
                                                                 BrokerOrder.state.in_(uncertain))).all()
    checks.append(Check("order_state_recovery", not stuck, "no UNKNOWN/SUBMITTING orders" if not stuck
                        else f"{len(stuck)} order(s) with uncertain state - reconcile"))

    # 11 audit trail append-only
    guarded = audit_guard.installed()
    checks.append(Check("audit_trail", guarded, "append-only guard installed" if guarded else "guard missing"))

    # 12 secure secrets: OS keychain backend and the broker password stored there
    backend = secrets._backend()
    if backend == "database":  # cloud: Fernet-encrypted per-user store
        sec_ok = secrets.get_secret("mt5_password", str(user.id)) is not None
    else:
        sec_ok = backend == "keyring" and secrets.stored_in_keychain("mt5_password", str(user.id))
    checks.append(Check("secure_secrets", sec_ok, f"secret backend={backend}; broker password in a protected store={sec_ok}"))

    # 13 explicit live mode (owner's switch with typed phrase)
    live_mode = bool(get_setting(db, user, "live_trading_enabled", False))
    checks.append(Check("explicit_live_mode", live_mode, "owner switched live mode on" if live_mode else "live mode is OFF"))

    # 14 a real, broker-specific live adapter shipped in this build
    elig = adapter_eligible(adapter)
    checks.append(Check("live_adapter", elig, "eligible live adapter" if elig else
                        "LIVE_ADAPTER_NOT_INCLUDED: this build ships no broker-specific live adapter (simulator only)"))

    allowed = all(c.ok for c in checks)
    status = "LIVE_ADAPTER_NOT_INCLUDED" if not REAL_ADAPTERS else ("OPEN" if allowed else "LOCKED")
    return {"allowed": allowed, "status": status, "checks": [c.as_json() for c in checks],
            "failed": [c.id for c in checks if not c.ok], "real_adapters": [a.__name__ for a in REAL_ADAPTERS],
            "approval": approval_out(appr) if appr else None, "evaluated_at": utcnow().isoformat()}


def assert_live_allowed(db: Session, user: User, adapter: BrokerAdapter | None) -> None:
    res = evaluate(db, user, adapter)
    if not res["allowed"] or res["status"] != "OPEN":
        db.add(AuditLog(user_id=user.id, category="SECURITY", action="live.gate_refused", entity_type="live_gate",
                        entity_id=res["status"][:60], after={"failed": res["failed"]}))
        db.commit()
        raise LiveLocked(res["status"], res["failed"])


# ---------------------------------------------------------------------------------------------- approvals
def approval_out(a: LiveApproval) -> dict[str, Any]:
    return {"id": str(a.id), "broker": a.broker, "account_ref": a.account_ref, "symbols": a.symbols, "note": a.note,
            "status": a.status, "requested_at": a.requested_at.isoformat(), "requested_by": str(a.requested_by),
            "approved_at": a.approved_at.isoformat() if a.approved_at else None,
            "approved_by": str(a.approved_by) if a.approved_by else None,
            "expires_at": a.expires_at.isoformat() if a.expires_at else None,
            "revoked_at": a.revoked_at.isoformat() if a.revoked_at else None, "revoke_reason": a.revoke_reason,
            "phrase": APPROVAL_PHRASE.format(account=a.account_ref)}


def request_approval(db: Session, user: User, actor_id: UUID, broker: str, account_ref: str, symbols: list[str],
                     note: str | None) -> LiveApproval:
    a = LiveApproval(user_id=user.id, broker=broker, account_ref=account_ref, symbols=sorted(set(symbols)), note=note,
                     status="PENDING", requested_by=actor_id)
    db.add(a)
    db.flush()
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="live.approval_requested", entity_type="live_approval",
                    entity_id=str(a.id), after={"broker": broker, "account_ref": account_ref, "symbols": a.symbols}))
    db.commit()
    return a


def _get(db: Session, user: User, approval_id: UUID) -> LiveApproval:
    a = db.get(LiveApproval, approval_id)
    if a is None or a.user_id != user.id:
        raise ApprovalError("NOT_FOUND", "approval not found", 404)
    return a


def approve(db: Session, user: User, actor: User, actor_role: str, approval_id: UUID, phrase: str) -> LiveApproval:
    if actor_role != "owner":
        raise ApprovalError("OWNER_ONLY", "only the owner can approve live trading", 403)
    a = _get(db, user, approval_id)
    if a.status != "PENDING":
        raise ApprovalError("NOT_PENDING", f"approval is {a.status}")
    if phrase.strip() != APPROVAL_PHRASE.format(account=a.account_ref):
        raise ApprovalError("PHRASE_MISMATCH", f'type exactly: {APPROVAL_PHRASE.format(account=a.account_ref)}', 422)
    risk = db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user.id, RiskConfiguration.account_id.is_(None)))
    if risk is None or risk.confirmed_by_owner_at is None:
        raise ApprovalError("RISK_NOT_CONFIRMED", "confirm the risk policy first")
    for other in db.scalars(select(LiveApproval).where(LiveApproval.user_id == user.id, LiveApproval.status == "APPROVED")):
        other.status, other.revoked_at, other.revoked_by, other.revoke_reason = "REVOKED", utcnow(), actor.id, "superseded"
    now = utcnow()
    a.status, a.approved_at, a.approved_by = "APPROVED", now, actor.id
    a.expires_at = now + timedelta(days=APPROVAL_DAYS)
    a.risk_confirmed_at = risk.confirmed_by_owner_at
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="live.approval_granted", entity_type="live_approval",
                    entity_id=str(a.id), after={"account_ref": a.account_ref, "expires_at": a.expires_at.isoformat()}))
    db.commit()
    return a


def revoke(db: Session, user: User, actor: User, approval_id: UUID, reason: str) -> LiveApproval:
    a = _get(db, user, approval_id)
    if a.status == "REVOKED":
        return a
    a.status, a.revoked_at, a.revoked_by, a.revoke_reason = "REVOKED", utcnow(), actor.id, (reason or "revoked")[:500]
    db.add(AuditLog(user_id=user.id, category="SECURITY", action="live.approval_revoked", entity_type="live_approval",
                    entity_id=str(a.id), after={"reason": a.revoke_reason}))
    db.commit()
    return a


def list_approvals(db: Session, user: User) -> list[LiveApproval]:
    return list(db.scalars(select(LiveApproval).where(LiveApproval.user_id == user.id).order_by(LiveApproval.requested_at.desc())))
