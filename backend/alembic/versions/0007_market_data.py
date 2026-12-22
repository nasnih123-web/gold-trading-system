"""Increment 2 market data: provider ticks (source + receive timestamps, provenance, quality), persisted provider
health, chunked dataset uploads (KNOWN_ISSUES #29).

Revision ID: 0007_market_data
Revises: 0006_risk_engine
Create Date: 2026-12-22

New tables only; no existing row is changed. Runs on SQLite (desktop) and PostgreSQL.
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_market_data"
down_revision = "0006_risk_engine"
branch_labels = None
depends_on = None

MONEY = sa.Numeric(precision=28, scale=10)


def upgrade() -> None:
    op.create_table("market_provider_states",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("provider_id", sa.String(length=40), nullable=False),
    sa.Column("health", sa.JSON(), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_market_provider_states_user_id_users")),
    sa.PrimaryKeyConstraint("user_id", "provider_id", name=op.f("pk_market_provider_states"))
    )
    op.create_table("provider_ticks",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("symbol", sa.String(length=40), nullable=False),
    sa.Column("provider_id", sa.String(length=40), nullable=False),
    sa.Column("provider_symbol", sa.String(length=40), nullable=False),
    sa.Column("bid", MONEY, nullable=True),
    sa.Column("ask", MONEY, nullable=True),
    sa.Column("last", MONEY, nullable=True),
    sa.Column("volume", MONEY, nullable=True),
    sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=True),
    sa.Column("received_timestamp", sa.DateTime(timezone=True), nullable=False),
    sa.Column("provenance", sa.String(length=20), nullable=False),
    sa.Column("delivery", sa.String(length=10), nullable=False),
    sa.Column("quality", sa.Integer(), nullable=False),
    sa.Column("unit", sa.String(length=80), nullable=True),
    sa.Column("meta", sa.JSON(), nullable=True),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_provider_ticks_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_ticks")),
    sa.UniqueConstraint("user_id", "provider_id", "symbol", "source_timestamp", name="uq_provider_ticks_source")
    )
    op.create_index("ix_provider_ticks_symbol_time", "provider_ticks", ["user_id", "symbol", "received_timestamp"], unique=False)
    op.create_table("dataset_uploads",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("symbol", sa.String(length=40), nullable=False),
    sa.Column("timeframe", sa.String(length=5), nullable=False),
    sa.Column("data_class", sa.String(length=10), nullable=False),
    sa.Column("source_label", sa.Text(), nullable=False),
    sa.Column("original_filename", sa.String(length=255), nullable=True),
    sa.Column("source_timezone", sa.String(length=40), nullable=False),
    sa.Column("status", sa.String(length=12), nullable=False),
    sa.Column("chunks", sa.Integer(), nullable=False),
    sa.Column("bytes", sa.Integer(), nullable=False),
    sa.Column("error", sa.Text(), nullable=True),
    sa.Column("dataset_id", sa.Uuid(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["dataset_id"], ["market_datasets.id"], name=op.f("fk_dataset_uploads_dataset_id_market_datasets"), ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_dataset_uploads_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_dataset_uploads"))
    )
    op.create_table("dataset_upload_chunks",
    sa.Column("upload_id", sa.Uuid(), nullable=False),
    sa.Column("seq", sa.Integer(), nullable=False),
    sa.Column("data", sa.Text(), nullable=False),
    sa.Column("sha256", sa.String(length=64), nullable=False),
    sa.ForeignKeyConstraint(["upload_id"], ["dataset_uploads.id"], name=op.f("fk_dataset_upload_chunks_upload_id_dataset_uploads"), ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("upload_id", "seq", name=op.f("pk_dataset_upload_chunks"))
    )


def downgrade() -> None:
    op.drop_table("dataset_upload_chunks")
    op.drop_table("dataset_uploads")
    op.drop_index("ix_provider_ticks_symbol_time", table_name="provider_ticks")
    op.drop_table("provider_ticks")
    op.drop_table("market_provider_states")
