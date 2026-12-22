"""Increment 6 forward-testing tests re-run on a real PostgreSQL whose schema came from `alembic upgrade head` (CI)."""

import pytest

from tests.test_inc06_forward import (  # noqa: F401
    test_crash_between_order_and_trade_record_replays_the_same_order,
    test_duplicate_decision_for_the_same_bar_is_refused_by_the_database,
    test_live_decides_only_on_fresh_closed_bars_and_fills_on_same_provenance,
    test_live_refuses_demo_data_and_fills_on_other_sources,
    test_replay_end_to_end_labelled_traceable_and_through_risk_engine,
    test_restart_resumes_from_cursor_without_duplicates,
    test_tampering_is_detected_and_definition_change_stops_the_run,
    test_validation_and_compare_side_by_side,
)

pytestmark = pytest.mark.postgres


@pytest.fixture
def db_client(pg_client):  # type: ignore[no-untyped-def]
    return pg_client


def test_concurrent_steps_on_postgres(pg_client) -> None:  # type: ignore[no-untyped-def]
    """Two workers step one run at once against PostgreSQL row locks + unique constraints."""
    import threading
    import uuid

    from sqlalchemy import func, select
    from sqlalchemy.orm import sessionmaker

    from app.models import ForwardDecision, ForwardRun, ForwardTrade, Order, User
    from app.services import forward as F
    from tests.test_inc06_forward import H, _demo_dataset, _replay

    c = pg_client
    run = _replay(c, _demo_dataset(c, 300))
    maker = sessionmaker(bind=c.engine, expire_on_commit=False)
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            for _ in range(20):
                with maker() as db:
                    r = db.get(ForwardRun, uuid.UUID(run["id"]))
                    F.step(db, db.get(User, r.user_id), r, 25)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    ts = [threading.Thread(target=worker) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors
    with maker() as db:
        bars = list(db.scalars(select(ForwardDecision.bar_time).where(ForwardDecision.run_id == uuid.UUID(run["id"]))))
        assert len(bars) == len(set(bars)) == 300
        assert db.scalar(select(func.count()).select_from(Order)) == db.scalar(select(func.count()).select_from(ForwardTrade))
    assert c.get(f"/api/v1/forward/runs/{run['id']}/verify", headers=H).json()["valid"] is True
