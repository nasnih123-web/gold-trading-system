"""Increment 4 + 5 API tests re-run on a real PostgreSQL whose schema came from `alembic upgrade head` (CI)."""

import pytest

from tests.test_inc04_chart_api import (  # noqa: F401
    test_drawing_validation,
    test_drawings_are_owned_by_account,
    test_drawings_crud_all_kinds_persist_and_scope,
    test_smc_endpoint_on_stored_fixture_dataset,
)
from tests.test_inc05_builder import (  # noqa: F401
    test_compile_uses_the_confirmed_risk_policy,
    test_graph_save_versions_load_and_publish,
    test_mql5_limits_binary_and_api,
    test_nl_draft_api_validates_saves_draft_and_touches_no_risk_or_orders,
)

pytestmark = pytest.mark.postgres


@pytest.fixture
def db_client(pg_client):  # type: ignore[no-untyped-def]
    return pg_client
