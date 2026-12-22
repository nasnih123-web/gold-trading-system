"""Increment 1 risk engine: drawdown state (high-water mark, halt/resume), per-period drawdown and cost policy,
swap in contract specs, per-account lock column for race-free risk checks.

Revision ID: 0006_risk_engine
Revises: 0005_v1_trading_core
Create Date: 2026-12-22

Batch operations keep the revision runnable on SQLite (desktop) and PostgreSQL. No data is rewritten: new policy
columns are NULL (= not set by the owner) and require_stop_loss defaults to false (previous behaviour).
"""
import sqlalchemy as sa
from alembic import op

revision = "0006_risk_engine"
down_revision = "0005_v1_trading_core"
branch_labels = None
depends_on = None

MONEY = sa.Numeric(precision=28, scale=10)


def upgrade() -> None:
    op.create_table(
        "account_risk_states",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("high_water_mark", MONEY, nullable=False),
        sa.Column("hwm_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("day_key", sa.String(length=10), nullable=False),
        sa.Column("day_start_equity", MONEY, nullable=False),
        sa.Column("week_key", sa.String(length=10), nullable=False),
        sa.Column("week_start_equity", MONEY, nullable=False),
        sa.Column("last_equity", MONEY, nullable=False),
        sa.Column("last_equity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("halted", sa.Boolean(), nullable=False),
        sa.Column("halt_policy", sa.String(length=20), nullable=True),
        sa.Column("halt_reason", sa.Text(), nullable=True),
        sa.Column("halt_drawdown_pct", MONEY, nullable=True),
        sa.Column("halt_equity", MONEY, nullable=True),
        sa.Column("halted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resume_note", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["trading_accounts.id"],
                                name=op.f("fk_account_risk_states_account_id_trading_accounts")),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_account_risk_states")),
    )
    with op.batch_alter_table("risk_configurations") as b:
        b.add_column(sa.Column("daily_drawdown_limit", MONEY, nullable=True))
        b.add_column(sa.Column("weekly_drawdown_limit", MONEY, nullable=True))
        b.add_column(sa.Column("require_stop_loss", sa.Boolean(), server_default="0", nullable=False))
        b.add_column(sa.Column("slippage_buffer_ticks", MONEY, nullable=True))
        b.add_column(sa.Column("expected_holding_nights", sa.Integer(), nullable=True))
        b.add_column(sa.Column("quote_max_age_seconds", sa.Integer(), nullable=True))
    with op.batch_alter_table("contract_specs") as b:
        b.add_column(sa.Column("swap_long", MONEY, nullable=True))
        b.add_column(sa.Column("swap_short", MONEY, nullable=True))
    with op.batch_alter_table("trading_accounts") as b:
        b.add_column(sa.Column("lock_version", sa.Integer(), server_default="0", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("trading_accounts") as b:
        b.drop_column("lock_version")
    with op.batch_alter_table("contract_specs") as b:
        b.drop_column("swap_short")
        b.drop_column("swap_long")
    with op.batch_alter_table("risk_configurations") as b:
        for c in ("quote_max_age_seconds", "expected_holding_nights", "slippage_buffer_ticks", "require_stop_loss",
                  "weekly_drawdown_limit", "daily_drawdown_limit"):
            b.drop_column(c)
    op.drop_table("account_risk_states")
