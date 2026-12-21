"""Increment 3: per-owner, broker-agnostic contract specifications.

Revision ID: 0003_contract_specs
Revises: 0002_backtest_runs
Create Date: 2026-12-21
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_contract_specs"
down_revision = "0002_backtest_runs"
branch_labels = None
depends_on = None

N = sa.Numeric(28, 10, asdecimal=True)


def upgrade() -> None:
    op.create_table(
        "contract_specs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.String(40), nullable=False),
        sa.Column("account_currency", sa.String(10), nullable=True),
        *[sa.Column(c, N, nullable=True) for c in (
            "contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume",
            "leverage", "margin_rate", "spread", "commission_per_lot_side",
        )],
        sa.Column("verification", sa.String(12), nullable=False),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_contract_specs_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_contract_specs"),
        sa.UniqueConstraint("user_id", "symbol", name="uq_contract_specs_user_symbol"),
    )


def downgrade() -> None:
    op.drop_table("contract_specs")
