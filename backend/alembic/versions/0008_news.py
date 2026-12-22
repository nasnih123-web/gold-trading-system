"""Increment 3 news and economic calendar: normalized headlines (dedupe keys, publication + ingest time, trust,
attribution, injection signals) and economic events (actual/forecast/previous/revision, impact, look-ahead time).

Revision ID: 0008_news
Revises: 0007_market_data
Create Date: 2026-12-22

New tables only. Runs on SQLite (desktop) and PostgreSQL.
"""
import sqlalchemy as sa
from alembic import op

revision = "0008_news"
down_revision = "0007_market_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("economic_events",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("source_id", sa.String(length=40), nullable=False),
    sa.Column("external_id", sa.String(length=200), nullable=False),
    sa.Column("title", sa.Text(), nullable=False),
    sa.Column("country", sa.String(length=8), nullable=True),
    sa.Column("currency", sa.String(length=8), nullable=True),
    sa.Column("categories", sa.JSON(), nullable=False),
    sa.Column("impact", sa.String(length=8), nullable=False),
    sa.Column("impact_source", sa.String(length=20), nullable=False),
    sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("time_precision", sa.String(length=10), nullable=False),
    sa.Column("tentative", sa.Boolean(), nullable=False),
    sa.Column("actual", sa.String(length=60), nullable=True),
    sa.Column("forecast", sa.String(length=60), nullable=True),
    sa.Column("previous", sa.String(length=60), nullable=True),
    sa.Column("revised_previous", sa.String(length=60), nullable=True),
    sa.Column("unit", sa.String(length=30), nullable=True),
    sa.Column("actual_published_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revisions", sa.JSON(), nullable=True),
    sa.Column("provenance", sa.String(length=20), nullable=False),
    sa.Column("source_url", sa.Text(), nullable=True),
    sa.Column("attribution", sa.Text(), nullable=True),
    sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("alerted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_economic_events_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_economic_events")),
    sa.UniqueConstraint("user_id", "source_id", "external_id", name="uq_economic_events_source")
    )
    op.create_index("ix_economic_events_time", "economic_events", ["user_id", "scheduled_at"], unique=False)
    op.create_table("news_items",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("source_id", sa.String(length=40), nullable=False),
    sa.Column("source_name", sa.String(length=200), nullable=False),
    sa.Column("title", sa.Text(), nullable=False),
    sa.Column("summary", sa.Text(), nullable=True),
    sa.Column("url", sa.Text(), nullable=True),
    sa.Column("language", sa.String(length=8), nullable=True),
    sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("dedupe_key", sa.String(length=64), nullable=False),
    sa.Column("title_key", sa.String(length=64), nullable=False),
    sa.Column("duplicate_of", sa.Uuid(), nullable=True),
    sa.Column("categories", sa.JSON(), nullable=False),
    sa.Column("trust", sa.String(length=20), nullable=False),
    sa.Column("provenance", sa.String(length=20), nullable=False),
    sa.Column("attribution", sa.Text(), nullable=True),
    sa.Column("injection_signals", sa.JSON(), nullable=True),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["duplicate_of"], ["news_items.id"], name=op.f("fk_news_items_duplicate_of_news_items"), ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_news_items_user_id_users")),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_news_items")),
    sa.UniqueConstraint("user_id", "dedupe_key", name="uq_news_items_dedupe")
    )
    op.create_index("ix_news_items_published", "news_items", ["user_id", "published_at"], unique=False)
    op.create_index("ix_news_items_title_key", "news_items", ["user_id", "title_key"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_news_items_title_key", table_name="news_items")
    op.drop_index("ix_news_items_published", table_name="news_items")
    op.drop_table("news_items")
    op.drop_index("ix_economic_events_time", table_name="economic_events")
    op.drop_table("economic_events")
