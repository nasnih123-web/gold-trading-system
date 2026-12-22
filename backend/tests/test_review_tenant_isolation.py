"""Systematic tenant isolation (independent review finding B1).

User A creates one of every resource kind. User B (role owner, so role gates never hide the ownership check) then calls
EVERY route that takes a resource ID - in the path, the query or the body - once per ID parameter, with A's ID in that
parameter and B's own (valid) values everywhere else. Every such call must be refused with 404, except list filters,
which must answer B's own (empty) list and never A's rows.

`test_every_id_route_is_covered` enumerates the application's routes and fails when a route that accepts a UUID (or a
list of IDs) is neither covered here nor listed in EXEMPT with a reason, so a new ID-taking route cannot slip through.
"""

from __future__ import annotations

import typing
from typing import Any
from uuid import UUID

import pytest
from pydantic import BaseModel
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.ratelimit import reset_memory
from app.models import NewsItemRow
from tests.test_inc06_forward import ALWAYS_LONG, FULL
from tests.test_inc09_security import H, _login, _mk, _paper, _routes


@pytest.fixture
def users_mode(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("GTS_AUTH_MODE", "users")
    get_settings.cache_clear()
    reset_memory()
    yield monkeypatch
    get_settings.cache_clear()
    reset_memory()


# Admin user management is installation administration, not tenant data: an owner/admin manages the accounts of the
# installation by design. Viewers are refused there (test_viewer_is_refused_on_every_mutating_route_and_admin_routes).
EXEMPT: dict[tuple[str, str, str], str] = {
    ("PUT", "/api/v1/auth/users/{uid}", "uid"): "installation administration (admin/owner only)",
    ("GET", "/api/v1/auth/users/{uid}/sessions", "uid"): "installation administration (admin/owner only)",
    ("POST", "/api/v1/auth/users/{uid}/revoke-sessions", "uid"): "installation administration (admin/owner only)",
}

# List routes whose ID is only a filter over the caller's own rows: a foreign ID yields an empty list, never A's rows.
LIST_FILTERS = {
    ("GET", "/api/v1/ledger", "account_id"),
    ("GET", "/api/v1/execution/orders", "account_id"),
    ("GET", "/api/v1/execution/positions", "account_id"),
    ("GET", "/api/v1/chart/drawings", "account_id"),
}


def _is_id_type(ann: Any) -> bool:
    if ann is UUID:
        return True
    return any(_is_id_type(a) for a in typing.get_args(ann))


def id_params() -> set[tuple[str, str, str]]:
    """(method, path, parameter) for every route parameter that carries a resource ID."""
    out: set[tuple[str, str, str]] = set()
    for r in _routes():
        names: list[str] = []
        for p in list(r.dependant.path_params) + list(r.dependant.query_params):
            if _is_id_type(p.field_info.annotation):
                names.append(p.name)
        for b in r.dependant.body_params:
            ann = b.field_info.annotation
            if isinstance(ann, type) and issubclass(ann, BaseModel):
                for k, f in ann.model_fields.items():
                    if _is_id_type(f.annotation) or k.endswith("_ids"):
                        names.append(k)
        for m in r.methods - {"HEAD", "OPTIONS"}:
            for n in names:
                out.add((m, r.path, n))
    return out


def _strategy(c, h, name: str) -> dict:  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/strategies", json={"name": name, "definition": ALWAYS_LONG}, headers=h)
    assert r.status_code in (200, 201), r.text
    return r.json()


def _world(c, h, tag: str) -> dict[str, str]:  # type: ignore[no-untyped-def]
    """One of every resource kind for the user behind `h`; returns their IDs."""
    ids: dict[str, str] = {}
    s = _strategy(c, h, f"{tag} secret strategy")
    ids["sid"], ids["version_id"] = s["id"], s["version_id"]
    acc = _paper(c, h)
    ids["account_id"] = acc["id"]
    manual = c.post("/api/v1/accounts", json={"alias": "Manual", "account_type": "MANUAL", "currency": "USD"}, headers=h).json()
    le = c.post(f"/api/v1/accounts/{manual['id']}/ledger", json={"entry_type": "DEPOSIT", "amount": "100"}, headers=h)
    assert le.status_code == 201, le.text
    ids["entry_id"] = le.json()["id"]
    base = {"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2640.3"}
    mk = c.post("/api/v1/execution/orders", json=base | {"idempotency_key": f"{tag}-market-1"}, headers=h)
    assert mk.status_code == 200, mk.text
    ids["position_id"] = mk.json()["order"]["position_id"]
    pend = c.post("/api/v1/execution/orders", json=base | {"order_type": "LIMIT", "price": "2600", "stop_loss": "2590",
                                                           "idempotency_key": f"{tag}-limit-1"}, headers=h)
    assert pend.status_code == 200, pend.text
    ids["order_id"] = pend.json()["order"]["id"]
    ds = c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": "H1", "bars": 300}, headers=h)
    assert ds.status_code in (200, 201), ds.text
    ids["dataset_id"] = ds.json()["id"]
    up = c.post("/api/v1/datasets/uploads", json={"symbol": "XAUUSD", "timeframe": "H1", "data_class": "FIXTURE",
                                                  "source_label": "tenant test fixture"}, headers=h)
    assert up.status_code == 201, up.text
    ids["upload_id"] = up.json()["id"]
    bt = c.post("/api/v1/backtests", json={"strategy_version_id": s["version_id"], "bars": 200, "contract_size": "100",
                                           "tick_size": "0.01", "tick_value": "1"}, headers=h)
    assert bt.status_code == 200 and bt.json()["id"], bt.text
    ids["backtest_id"] = bt.json()["id"]
    wf = c.post("/api/v1/backtests/walk-forward", json={"strategy_version_id": s["version_id"], "bars": 600,
                                                        "contract_size": "100", "grid": {"stop_loss.value": [5, 10]},
                                                        "folds": 2, "min_trades": 1}, headers=h)
    assert wf.status_code == 200, wf.text
    ids["wf_run_id"] = wf.json()["id"]
    dr = c.post("/api/v1/chart/drawings", json={"symbol": "XAUUSD", "timeframe": "H1", "kind": "horizontal_line",
                                                "points": [{"p": 2650.0}]}, headers=h)
    assert dr.status_code == 201, dr.text
    ids["did"] = dr.json()["id"]
    g = c.post("/api/v1/strategy-builder/graphs", json={"name": f"{tag} flow", "graph": _graph()}, headers=h)
    assert g.status_code in (200, 201), g.text
    ids["graph_key"] = g.json()["graph_key"]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=h).status_code == 200
    fr = c.post("/api/v1/forward/runs", json={"mode": "REPLAY", "strategy_version_id": s["version_id"], "symbol": "XAUUSD",
                                              "timeframe": "H1", "volume": "0.1", "dataset_id": ids["dataset_id"],
                                              "initial_balance": "10000"}, headers=h)
    assert fr.status_code == 201, fr.text
    ids["run_id"] = fr.json()["id"]
    la = c.post("/api/v1/live/approvals", json={"broker": "Fixture", "account_ref": f"{tag}1", "symbols": ["XAUUSD"]}, headers=h)
    assert la.status_code == 201, la.text
    ids["approval_id"] = la.json()["id"]
    ids["session_id"] = next(x["id"] for x in c.get("/api/v1/auth/sessions", headers=h).json() if x["current"])
    notes = c.get("/api/v1/notifications", headers=h).json()
    assert notes, "the paper fill should have produced a notification"
    ids["nid"] = notes[0]["id"]
    return ids


def _graph() -> dict:
    from tests.test_inc05_builder import ema_cross

    return ema_cross()


Req = tuple[str, str, dict | None]  # method, url, json body


def cases(a: dict[str, str], b: dict[str, str]) -> dict[tuple[str, str, str], Req]:
    """(method, route path, parameter) -> request with A's ID in that parameter and B's own values elsewhere."""
    bt = {"bars": 200, "contract_size": "100", "tick_size": "0.01", "tick_value": "1"}
    wf = {"bars": 600, "contract_size": "100", "grid": {"stop_loss.value": [5, 10]}, "folds": 2, "min_trades": 1}
    order = {"symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2640.3"}
    fwd = {"mode": "REPLAY", "symbol": "XAUUSD", "timeframe": "H1", "volume": "0.1", "initial_balance": "10000"}
    p = "/api/v1"
    return {
        ("DELETE", f"{p}/auth/sessions/{{session_id}}", "session_id"): ("DELETE", f"{p}/auth/sessions/{a['session_id']}", None),
        ("POST", f"{p}/trading/risk/resume", "account_id"):
            ("POST", f"{p}/trading/risk/resume", {"account_id": a["account_id"], "phrase": "RESUME TRADING"}),
        ("GET", f"{p}/strategies/{{sid}}", "sid"): ("GET", f"{p}/strategies/{a['sid']}", None),
        ("GET", f"{p}/strategies/{{sid}}/versions/{{version}}", "sid"): ("GET", f"{p}/strategies/{a['sid']}/versions/1", None),
        ("GET", f"{p}/strategies/{{sid}}/history", "sid"): ("GET", f"{p}/strategies/{a['sid']}/history", None),
        ("POST", f"{p}/strategies/{{sid}}/versions", "sid"):
            ("POST", f"{p}/strategies/{a['sid']}/versions", {"definition": ALWAYS_LONG}),
        ("POST", f"{p}/strategies/{{sid}}/duplicate", "sid"): ("POST", f"{p}/strategies/{a['sid']}/duplicate", {}),
        ("POST", f"{p}/strategies/{{sid}}/archive", "sid"): ("POST", f"{p}/strategies/{a['sid']}/archive", {}),
        ("POST", f"{p}/backtests", "strategy_version_id"):
            ("POST", f"{p}/backtests", bt | {"strategy_version_id": a["version_id"]}),
        ("POST", f"{p}/backtests", "dataset_id"):
            ("POST", f"{p}/backtests", bt | {"strategy_version_id": b["version_id"], "data_source": "DATASET",
                                             "dataset_id": a["dataset_id"]}),
        ("POST", f"{p}/backtests/walk-forward", "strategy_version_id"):
            ("POST", f"{p}/backtests/walk-forward", wf | {"strategy_version_id": a["version_id"]}),
        ("POST", f"{p}/backtests/walk-forward", "dataset_id"):
            ("POST", f"{p}/backtests/walk-forward", wf | {"strategy_version_id": b["version_id"], "data_source": "DATASET",
                                                          "dataset_id": a["dataset_id"]}),
        ("POST", f"{p}/backtests/walk-forward/runs/{{run_id}}/reproduce", "run_id"):
            ("POST", f"{p}/backtests/walk-forward/runs/{a['wf_run_id']}/reproduce", None),
        ("POST", f"{p}/backtests/{{run_id}}/reproduce", "run_id"): ("POST", f"{p}/backtests/{a['backtest_id']}/reproduce", None),
        ("GET", f"{p}/datasets/{{dataset_id}}", "dataset_id"): ("GET", f"{p}/datasets/{a['dataset_id']}", None),
        ("GET", f"{p}/datasets/{{dataset_id}}/candles", "dataset_id"): ("GET", f"{p}/datasets/{a['dataset_id']}/candles", None),
        ("DELETE", f"{p}/datasets/{{dataset_id}}", "dataset_id"): ("DELETE", f"{p}/datasets/{a['dataset_id']}", None),
        ("PUT", f"{p}/datasets/uploads/{{upload_id}}/chunks/{{seq}}", "upload_id"):
            ("PUT", f"{p}/datasets/uploads/{a['upload_id']}/chunks/0", {"data": "t,o,h,l,c\n"}),
        ("GET", f"{p}/datasets/uploads/{{upload_id}}", "upload_id"): ("GET", f"{p}/datasets/uploads/{a['upload_id']}", None),
        ("POST", f"{p}/datasets/uploads/{{upload_id}}/complete", "upload_id"):
            ("POST", f"{p}/datasets/uploads/{a['upload_id']}/complete", None),
        ("POST", f"{p}/accounts/{{account_id}}/archive", "account_id"): ("POST", f"{p}/accounts/{a['account_id']}/archive", None),
        ("GET", f"{p}/ledger", "account_id"): ("GET", f"{p}/ledger?account_id={a['account_id']}", None),
        ("POST", f"{p}/accounts/{{account_id}}/ledger", "account_id"):
            ("POST", f"{p}/accounts/{a['account_id']}/ledger", {"entry_type": "DEPOSIT", "amount": "1"}),
        ("POST", f"{p}/ledger/{{entry_id}}/confirm", "entry_id"): ("POST", f"{p}/ledger/{a['entry_id']}/confirm", None),
        ("POST", f"{p}/execution/orders", "account_id"):
            ("POST", f"{p}/execution/orders", order | {"account_id": a["account_id"], "idempotency_key": "b-foreign-acc"}),
        ("POST", f"{p}/execution/orders", "strategy_id"):
            ("POST", f"{p}/execution/orders", order | {"account_id": b["account_id"], "strategy_id": a["sid"],
                                                      "idempotency_key": "b-foreign-strategy"}),
        ("GET", f"{p}/execution/orders", "account_id"): ("GET", f"{p}/execution/orders?account_id={a['account_id']}", None),
        ("POST", f"{p}/execution/orders/{{order_id}}/cancel", "order_id"):
            ("POST", f"{p}/execution/orders/{a['order_id']}/cancel", None),
        ("GET", f"{p}/execution/positions", "account_id"):
            ("GET", f"{p}/execution/positions?account_id={a['account_id']}&status=ALL", None),
        ("PUT", f"{p}/execution/positions/{{position_id}}", "position_id"):
            ("PUT", f"{p}/execution/positions/{a['position_id']}", {"note": "b was here"}),
        ("POST", f"{p}/execution/positions/{{position_id}}/close", "position_id"):
            ("POST", f"{p}/execution/positions/{a['position_id']}/close", None),
        ("GET", f"{p}/accounts/{{account_id}}/reconcile", "account_id"): ("GET", f"{p}/accounts/{a['account_id']}/reconcile", None),
        ("POST", f"{p}/signals/scan", "strategy_version_id"):
            ("POST", f"{p}/signals/scan", {"strategy_version_id": a["version_id"], "bars": 200}),
        ("POST", f"{p}/signals/scan", "dataset_id"):
            ("POST", f"{p}/signals/scan", {"strategy_version_id": b["version_id"], "data_source": "DATASET",
                                           "dataset_id": a["dataset_id"]}),
        ("POST", f"{p}/notifications/{{nid}}/read", "nid"): ("POST", f"{p}/notifications/{a['nid']}/read", None),
        ("POST", f"{p}/news/ai-brief", "item_ids"): ("POST", f"{p}/news/ai-brief", {"question": "what?", "item_ids": [a["news_id"]]}),
        ("GET", f"{p}/chart/drawings", "account_id"):
            ("GET", f"{p}/chart/drawings?symbol=XAUUSD&timeframe=H1&account_id={a['account_id']}", None),
        ("POST", f"{p}/chart/drawings", "account_id"):
            ("POST", f"{p}/chart/drawings", {"symbol": "XAUUSD", "timeframe": "H1", "kind": "horizontal_line",
                                             "points": [{"p": 1.0}], "account_id": a["account_id"]}),
        ("PUT", f"{p}/chart/drawings/{{did}}", "did"): ("PUT", f"{p}/chart/drawings/{a['did']}", {"visible": False, "revision": 1}),
        ("DELETE", f"{p}/chart/drawings/{{did}}", "did"): ("DELETE", f"{p}/chart/drawings/{a['did']}", None),
        ("GET", f"{p}/chart/smc", "dataset_id"): ("GET", f"{p}/chart/smc?dataset_id={a['dataset_id']}", None),
        ("POST", f"{p}/strategy-builder/graphs", "graph_key"):
            ("POST", f"{p}/strategy-builder/graphs", {"name": "b on a", "graph": _graph(), "graph_key": a["graph_key"]}),
        ("GET", f"{p}/strategy-builder/graphs/{{key}}", "key"): ("GET", f"{p}/strategy-builder/graphs/{a['graph_key']}", None),
        ("GET", f"{p}/strategy-builder/graphs/{{key}}/versions/{{version}}", "key"):
            ("GET", f"{p}/strategy-builder/graphs/{a['graph_key']}/versions/1", None),
        ("POST", f"{p}/strategy-builder/graphs/{{key}}/versions/{{version}}/publish", "key"):
            ("POST", f"{p}/strategy-builder/graphs/{a['graph_key']}/versions/1/publish", {}),
        ("POST", f"{p}/strategy-builder/graphs/{{key}}/versions/{{version}}/publish", "strategy_id"):
            ("POST", f"{p}/strategy-builder/graphs/{b['graph_key']}/versions/1/publish", {"strategy_id": a["sid"]}),
        ("POST", f"{p}/forward/runs", "strategy_version_id"):
            ("POST", f"{p}/forward/runs", fwd | {"strategy_version_id": a["version_id"], "dataset_id": b["dataset_id"]}),
        ("POST", f"{p}/forward/runs", "dataset_id"):
            ("POST", f"{p}/forward/runs", fwd | {"strategy_version_id": b["version_id"], "dataset_id": a["dataset_id"]}),
        ("POST", f"{p}/forward/runs", "account_id"):
            ("POST", f"{p}/forward/runs", fwd | {"mode": "LIVE", "strategy_version_id": b["version_id"], "provider_id": "fixture",
                                                 "account_id": a["account_id"]}),
        ("GET", f"{p}/forward/runs/{{run_id}}", "run_id"): ("GET", f"{p}/forward/runs/{a['run_id']}", None),
        ("POST", f"{p}/forward/runs/{{run_id}}/{{action}}", "run_id"): ("POST", f"{p}/forward/runs/{a['run_id']}/start", None),
        ("GET", f"{p}/forward/runs/{{run_id}}/decisions", "run_id"): ("GET", f"{p}/forward/runs/{a['run_id']}/decisions", None),
        ("GET", f"{p}/forward/runs/{{run_id}}/compare", "run_id"):
            ("GET", f"{p}/forward/runs/{a['run_id']}/compare?backtest_id={b['backtest_id']}", None),
        ("GET", f"{p}/forward/runs/{{run_id}}/compare", "backtest_id"):
            ("GET", f"{p}/forward/runs/{b['run_id']}/compare?backtest_id={a['backtest_id']}", None),
        ("GET", f"{p}/forward/runs/{{run_id}}/verify", "run_id"): ("GET", f"{p}/forward/runs/{a['run_id']}/verify", None),
        ("POST", f"{p}/live/approvals/{{approval_id}}/approve", "approval_id"):
            ("POST", f"{p}/live/approvals/{a['approval_id']}/approve", {"phrase": "x"}),
        ("POST", f"{p}/live/approvals/{{approval_id}}/revoke", "approval_id"):
            ("POST", f"{p}/live/approvals/{a['approval_id']}/revoke", {}),
    }


def _placeholder_cases() -> set[tuple[str, str, str]]:
    z = "00000000-0000-0000-0000-000000000000"
    return set(cases({k: z for k in _KEYS}, {k: z for k in _KEYS}))


_KEYS = ["sid", "version_id", "account_id", "entry_id", "position_id", "order_id", "dataset_id", "upload_id", "backtest_id",
         "wf_run_id", "did", "graph_key", "run_id", "approval_id", "session_id", "nid", "news_id"]


def test_every_id_route_is_covered() -> None:
    found = id_params()
    assert len(found) > 50
    covered = _placeholder_cases() | set(EXEMPT)
    missing = sorted(found - covered)
    assert missing == [], f"routes taking a resource ID without a tenant-isolation case: {missing}"
    stale = sorted(covered - found)
    assert stale == [], f"tenant cases for routes/parameters that no longer exist: {stale}"


def _send(c, h, req: Req):  # type: ignore[no-untyped-def]
    m, url, body = req
    return c.request(m, url, headers=h, json=body) if body is not None else c.request(m, url, headers=h)


def test_user_b_is_refused_every_resource_of_user_a(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _mk(c, "a@example.com")
    _mk(c, "b@example.com")
    ha = _login(c, "a@example.com")
    hb0 = _login(c, "b@example.com")
    # B becomes an owner so that owner/admin role gates pass and only the ownership check can refuse.
    me_b = c.get("/api/v1/auth/me", headers=hb0).json()
    assert c.put(f"/api/v1/auth/users/{me_b['id']}", json={"role": "owner"}, headers=H).status_code == 200
    hb = _login(c, "b@example.com")
    a, b = _world(c, ha, "a"), _world(c, hb, "b")
    with sessionmaker(bind=c.engine, expire_on_commit=False)() as s:
        me_a = c.get("/api/v1/auth/me", headers=ha).json()
        row = NewsItemRow(user_id=UUID(me_a["id"]), source_id="fixture", source_name="Fixture", title="A-ONLY HEADLINE",
                          summary="private to A", url="https://example.invalid/a", dedupe_key="a-only", title_key="a only",
                          categories=[], trust="UNTRUSTED", provenance="FIXTURE")
        s.add(row)
        s.commit()
        a["news_id"], b["news_id"] = str(row.id), str(row.id)
    secret_markers = ("a secret strategy", "A-ONLY HEADLINE", a["account_id"], a["order_id"], a["position_id"])
    failures: list[str] = []
    for key, req in cases(a, b).items():
        r = _send(c, hb, req)
        if key in LIST_FILTERS:
            ok = r.status_code == 200 and r.json() == []
        elif key[2] == "item_ids":  # headlines are selected from B's own rows first; A's ID matches nothing of B's
            ok = r.status_code in (404, 409) or "A-ONLY HEADLINE" not in r.text
        else:
            ok = r.status_code == 404
        if ok and any(mk in r.text for mk in secret_markers):
            ok = False
        if not ok:
            failures.append(f"{key}: {r.status_code} {r.text[:160]}")
    assert failures == [], "\n".join(failures)
    # A's resources are untouched by B's attempts
    assert c.get(f"/api/v1/strategies/{a['sid']}", headers=ha).status_code == 200
    assert c.get(f"/api/v1/datasets/{a['dataset_id']}", headers=ha).status_code == 200
    assert c.get("/api/v1/chart/drawings?symbol=XAUUSD&timeframe=H1", headers=ha).json()[0]["visible"] is True
    assert any(o["id"] == a["order_id"] and o["status"] == "PENDING" for o in c.get("/api/v1/execution/orders", headers=ha).json())
    assert c.get("/api/v1/signals", headers=ha).json() == []  # B's scan of A's version stored nothing under A's strategy


def test_review_poc_cross_tenant_strategy_version_is_refused(users_mode, db_client) -> None:  # type: ignore[no-untyped-def]
    """Regression for the reviewer's PoC (B1): on 51de2ef both calls answered 200 and leaked A's rule text / definition."""
    c = db_client
    _mk(c, "a@example.com")
    _mk(c, "b@example.com")
    ha, hb = _login(c, "a@example.com"), _login(c, "b@example.com")
    vid = c.post("/api/v1/strategies", json={"name": "A secret", "definition": ALWAYS_LONG}, headers=ha).json()["version_id"]
    assert all(x["name"] != "A secret" for x in c.get("/api/v1/strategies", headers=hb).json())
    scan = c.post("/api/v1/signals/scan", json={"strategy_version_id": vid, "bars": 200}, headers=hb)
    assert scan.status_code == 404 and "close gt" not in scan.text, scan.text
    bt = c.post("/api/v1/backtests", json={"strategy_version_id": vid, "bars": 200, "contract_size": "100",
                                           "tick_size": "0.01", "tick_value": "1"}, headers=hb)
    assert bt.status_code == 404, bt.text
    wf = c.post("/api/v1/backtests/walk-forward", json={"strategy_version_id": vid, "bars": 600, "contract_size": "100",
                                                        "grid": {"stop_loss.value": [5, 10]}, "folds": 2}, headers=hb)
    assert wf.status_code == 404, wf.text
    assert c.get("/api/v1/backtests", headers=hb).json() == []  # nothing of A's definition stored under B
    # A still can use it
    assert c.post("/api/v1/signals/scan", json={"strategy_version_id": vid, "bars": 200}, headers=ha).status_code == 200

