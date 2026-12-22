"""Increment 4 + 5: chart drawings (per user / account / symbol / timeframe), Strategy Builder graph versions, and
compiler traceability columns on strategy_versions.

Revision ID: 0009_chart_builder
Revises: 0008_news
Create Date: 2026-12-22

New tables + three nullable columns. Runs on SQLite (desktop, batch mode for the column changes) and PostgreSQL.
"""
import sqlalchemy as sa
from alembic import op

revision = "0009_chart_builder"
down_revision = "0008_news"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("chart_drawings",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("account_id", sa.Uuid(), nullable=True),
    sa.Column("symbol", sa.String(length=40), nullable=False),
    sa.Column("timeframe", sa.String(length=5), nullable=False),
    sa.Column("kind", sa.String(length=24), nullable=False),
    sa.Column("points", sa.JSON(), nullable=False),
    sa.Column("style", sa.JSON(), nullable=False),
    sa.Column("text", sa.String(length=500), nullable=True),
    sa.Column("visible", sa.Boolean(), nullable=False),
    sa.Column("revision", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["account_id"], ["trading_accounts.id"], name=op.f("fk_chart_drawings_account_id_trading_accounts")),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_chart_drawings_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_chart_drawings")),
    )
    op.create_index("ix_chart_drawings_scope", "chart_drawings", ["user_id", "symbol", "timeframe"], unique=False)
    with op.batch_alter_table("strategy_versions") as b:
        b.add_column(sa.Column("compiler_version", sa.String(length=40), nullable=True))
        b.add_column(sa.Column("source_sha256", sa.String(length=64), nullable=True))
        b.add_column(sa.Column("origin", sa.JSON(), nullable=True))
    op.create_table("strategy_graphs",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("graph_key", sa.Uuid(), nullable=False),
    sa.Column("version", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=120), nullable=False),
    sa.Column("graph", sa.JSON(), nullable=False),
    sa.Column("graph_sha256", sa.String(length=64), nullable=False),
    sa.Column("compiler_version", sa.String(length=40), nullable=False),
    sa.Column("compile_status", sa.String(length=10), nullable=False),
    sa.Column("compile_errors", sa.JSON(), nullable=False),
    sa.Column("strategy_version_id", sa.Uuid(), nullable=True),
    sa.Column("note", sa.String(length=500), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["strategy_version_id"], ["strategy_versions.id"], name=op.f("fk_strategy_graphs_strategy_version_id_strategy_versions")),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_strategy_graphs_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_strategy_graphs")),
    sa.UniqueConstraint("graph_key", "version", name="uq_strategy_graphs_key_version"),
    )
    op.create_index("ix_strategy_graphs_user", "strategy_graphs", ["user_id", "graph_key"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_strategy_graphs_user", table_name="strategy_graphs")
    op.drop_table("strategy_graphs")
    with op.batch_alter_table("strategy_versions") as b:
        b.drop_column("origin")
        b.drop_column("source_sha256")
        b.drop_column("compiler_version")
    op.drop_index("ix_chart_drawings_scope", table_name="chart_drawings")
    op.drop_table("chart_drawings")
