"""Phase 1: backtest_runs table (explicit migration).

Revision ID: 0002_backtest_runs
Revises: 0001_initial
Create Date: 2026-12-21
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_backtest_runs"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("strategy_version_id", sa.Uuid(), nullable=True),
        sa.Column("symbol", sa.String(40), nullable=False),
        sa.Column("timeframe", sa.String(5), nullable=False),
        sa.Column("data_source", sa.String(20), nullable=False),
        sa.Column("bar_count", sa.Integer(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_backtest_runs_user_id_users"),
        sa.ForeignKeyConstraint(["strategy_version_id"], ["strategy_versions.id"], name="fk_backtest_runs_strategy_version_id_strategy_versions"),
        sa.PrimaryKeyConstraint("id", name="pk_backtest_runs"),
    )
    op.create_index("ix_backtest_runs_user_created", "backtest_runs", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_backtest_runs_user_created", table_name="backtest_runs")
    op.drop_table("backtest_runs")
