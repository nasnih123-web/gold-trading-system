"""Runs the persistence-heavy API tests again on a real PostgreSQL (CI service, migrated with Alembic).

The imported test functions are collected here a second time; inside this module `db_client` resolves to the
PostgreSQL client below instead of in-memory SQLite. Without GTS_TEST_PG_URL every test here is skipped.
"""

import pytest

from tests.test_datasets_repro import (  # noqa: F401
    test_backtest_on_dataset_is_labelled_and_reproducible,
    test_dataset_import_classes_dedupe_and_reads,
    test_demo_run_reproducible_inline_csv_is_not,
    test_unused_dataset_can_be_deleted_and_mismatch_rejected,
)
from tests.test_phase1_api import test_strategies_seed_crud_and_versions  # noqa: F401
from tests.test_v1_paper_execution import (  # noqa: F401
    test_emergency_stop_cancel_close,
    test_live_is_locked_even_when_enabled,
    test_paper_fill_pnl_idempotency_and_close,
    test_risk_gate_rejects_and_sl_tp_and_limit_orders,
)
from tests.test_v1_specs_currency import test_api_fx_profiles_units_and_user_verification  # noqa: F401
from tests.test_v1_strategies_signals import (  # noqa: F401
    test_new_version_source_type_and_updated_at,
    test_signal_scan_matches_backtest_decision,
    test_walk_forward_is_stored_reproducible_and_chained,
)

pytestmark = pytest.mark.postgres


@pytest.fixture
def db_client(pg_client):  # type: ignore[no-untyped-def]
    return pg_client
