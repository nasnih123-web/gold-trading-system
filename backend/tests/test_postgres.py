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
from tests.test_inc01_risk_engine import (  # noqa: F401
    test_aggregate_risk_uses_each_positions_own_spec_and_currency,
    test_cash_flows_move_the_high_water_mark_not_the_drawdown,
    test_drawdown_within_limit_then_breach_halts_and_owner_resume,
    test_equity_includes_unrealized_pnl_and_risk_uses_equity,
    test_insufficient_and_incomplete_margin_are_rejected,
    test_multi_currency_account_converts_risk_margin_and_commission,
    test_no_stop_loss_under_mandatory_stop_policy,
    test_pending_is_cancelled_when_account_is_halted,
    test_pending_order_is_revalidated_at_activation,
    test_pending_order_respects_emergency_stale_quote_and_max_positions,
    test_per_trade_risk_includes_spread_slippage_commission_and_swap,
    test_stale_or_invalid_quote_gives_no_equity_and_no_order,
    test_volume_above_max_or_below_min_is_refused_never_adjusted,
)
from tests.test_inc02_market_data import (  # noqa: F401
    feed,
    test_api_poll_stores_ticks_quotes_become_real_then_stale_then_manual,
    test_api_series_from_ticks_and_health_survives_restart,
    test_chunked_upload_api_equals_single_import_and_dedupes,
)
from tests.test_inc03_news import (  # noqa: F401
    news,
    test_api_calendar_filters_revisions_markers_lookahead_and_alerts,
    test_api_ingest_dedupe_freshness_attribution_and_failure_isolation,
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
