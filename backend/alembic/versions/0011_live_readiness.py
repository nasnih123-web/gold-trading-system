"""Increment 8: live readiness - broker_orders (persisted order lifecycle for broker adapters; simulator only in this
build) and live_approvals (owner approval workflow for the Live Safety Gate).

Revision ID: 0011_live_readiness
Revises: 0010_forward_testing
Create Date: 2026-12-22

New tables only. Runs on SQLite (desktop) and PostgreSQL.
"""
import sqlalchemy as sa
from alembic import op

revision = '0011_live_readiness'
down_revision = '0010_forward_testing'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('broker_orders',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('adapter', sa.String(length=40), nullable=False),
    sa.Column('account_ref', sa.String(length=80), nullable=False),
    sa.Column('client_order_id', sa.String(length=80), nullable=False),
    sa.Column('broker_order_id', sa.String(length=80), nullable=True),
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('side', sa.String(length=4), nullable=False),
    sa.Column('order_type', sa.String(length=20), nullable=False),
    sa.Column('volume', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('request_sha256', sa.String(length=64), nullable=False),
    sa.Column('state', sa.String(length=20), nullable=False),
    sa.Column('filled_volume', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('avg_fill_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('history', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_broker_orders_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_broker_orders')),
    sa.UniqueConstraint('user_id', 'client_order_id', name='uq_broker_orders_user_client_id')
    )
    op.create_index('ix_broker_orders_user_state', 'broker_orders', ['user_id', 'state'], unique=False)
    op.create_table('live_approvals',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('broker', sa.String(length=80), nullable=False),
    sa.Column('account_ref', sa.String(length=80), nullable=False),
    sa.Column('symbols', sa.JSON(), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('requested_by', sa.Uuid(), nullable=False),
    sa.Column('requested_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('risk_confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_by', sa.Uuid(), nullable=True),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoke_reason', sa.Text(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], name=op.f('fk_live_approvals_approved_by_users')),
    sa.ForeignKeyConstraint(['requested_by'], ['users.id'], name=op.f('fk_live_approvals_requested_by_users')),
    sa.ForeignKeyConstraint(['revoked_by'], ['users.id'], name=op.f('fk_live_approvals_revoked_by_users')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_live_approvals_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_live_approvals'))
    )
    op.create_index('ix_live_approvals_user_status', 'live_approvals', ['user_id', 'status'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_live_approvals_user_status', table_name='live_approvals')
    op.drop_table('live_approvals')
    op.drop_index('ix_broker_orders_user_state', table_name='broker_orders')
    op.drop_table('broker_orders')
