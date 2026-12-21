"""Initial schema (Phase 0).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-21

Creates all Phase 0 tables from the ORM metadata snapshot. Later migrations must be explicit
(autogenerate + review), never create_all.
"""
from alembic import op

import app.models  # noqa: F401
from app.database.base import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


# Frozen list: this revision must only ever create the Phase 0 tables, even as the ORM grows.
PHASE0_TABLES = ["users", "instruments", "market_ticks", "trading_accounts", "strategies", "strategy_versions",
                 "trading_signals", "orders", "risk_configurations", "audit_logs"]


def _tables():  # type: ignore[no-untyped-def]
    return [Base.metadata.tables[n] for n in PHASE0_TABLES]


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), tables=_tables())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), tables=_tables())
