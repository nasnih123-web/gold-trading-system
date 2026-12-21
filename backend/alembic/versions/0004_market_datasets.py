"""Increment 4: historical data store and backtest reproducibility columns.

Revision ID: 0004_market_datasets
Revises: 0003_contract_specs
Create Date: 2026-12-21
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_market_datasets"
down_revision = "0003_contract_specs"
branch_labels = None
depends_on = None

N = sa.Numeric(28, 10, asdecimal=True)
TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "market_datasets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(40), nullable=False),
        sa.Column("timeframe", sa.String(5), nullable=False),
        sa.Column("data_class", sa.String(10), nullable=False),
        sa.Column("source_label", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("file_sha256", sa.String(64), nullable=True),
        sa.Column("data_sha256", sa.String(64), nullable=False),
        sa.Column("bar_count", sa.Integer(), nullable=False),
        sa.Column("first_bar", TS, nullable=False),
        sa.Column("last_bar", TS, nullable=False),
        sa.Column("timezone", sa.String(40), nullable=False),
        sa.Column("validation", sa.JSON(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_market_datasets_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_market_datasets"),
        sa.UniqueConstraint("user_id", "symbol", "timeframe", "data_sha256", name="uq_market_datasets_user_content"),
    )
    op.create_table(
        "market_candles",
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("t", TS, nullable=False),
        sa.Column("o", N, nullable=False),
        sa.Column("h", N, nullable=False),
        sa.Column("l", N, nullable=False),
        sa.Column("c", N, nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["market_datasets.id"], name="fk_market_candles_dataset_id_market_datasets", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("dataset_id", "t", name="pk_market_candles"),
    )
    with op.batch_alter_table("backtest_runs") as b:
        b.add_column(sa.Column("dataset_id", sa.Uuid(), nullable=True))
        b.add_column(sa.Column("data_class", sa.String(10), nullable=True))
        b.add_column(sa.Column("engine_version", sa.String(20), nullable=True))
        b.add_column(sa.Column("data_sha256", sa.String(64), nullable=True))
        b.add_column(sa.Column("config_sha256", sa.String(64), nullable=True))
        b.add_column(sa.Column("result_sha256", sa.String(64), nullable=True))
        b.create_foreign_key("fk_backtest_runs_dataset_id_market_datasets", "market_datasets", ["dataset_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("backtest_runs") as b:
        b.drop_constraint("fk_backtest_runs_dataset_id_market_datasets", type_="foreignkey")
        for c in ("result_sha256", "config_sha256", "data_sha256", "engine_version", "data_class", "dataset_id"):
            b.drop_column(c)
    op.drop_table("market_candles")
    op.drop_table("market_datasets")
