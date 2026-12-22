"""Initial schema (Phase 0).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-21

Explicit DDL for the 10 Phase 0 tables (KNOWN_ISSUES #4). It was generated once from the Phase 0 ORM snapshot
and is now frozen: it no longer imports the ORM, so later model changes cannot leak into this revision.
The DDL is identical to what the earlier create_all-based revision produced, so existing databases stay valid.
"""
import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('instruments',
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('market', sa.String(length=20), nullable=False),
    sa.Column('category', sa.String(length=30), nullable=False),
    sa.Column('quote_currency', sa.String(length=10), nullable=False),
    sa.Column('base_currency', sa.String(length=10), nullable=True),
    sa.Column('precision', sa.Integer(), nullable=True),
    sa.Column('contract_size', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('minimum_volume', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('volume_step', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('tick_size', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('source_metadata', sa.JSON(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_instruments')),
    sa.UniqueConstraint('symbol', name=op.f('uq_instruments_symbol'))
    )
    op.create_table('users',
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('display_name', sa.String(length=120), nullable=False),
    sa.Column('locale', sa.String(length=8), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('audit_logs',
    sa.Column('user_id', sa.Uuid(), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('category', sa.String(length=30), nullable=False),
    sa.Column('action', sa.String(length=80), nullable=False),
    sa.Column('entity_type', sa.String(length=60), nullable=True),
    sa.Column('entity_id', sa.String(length=60), nullable=True),
    sa.Column('before', sa.JSON(), nullable=True),
    sa.Column('after', sa.JSON(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_audit_logs_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
    )
    op.create_table('market_ticks',
    sa.Column('instrument_id', sa.Uuid(), nullable=False),
    sa.Column('provider_id', sa.String(length=60), nullable=False),
    sa.Column('bid', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('ask', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('last_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('volume', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('event_timestamp', sa.DateTime(timezone=True), nullable=False),
    sa.Column('received_timestamp', sa.DateTime(timezone=True), nullable=False),
    sa.Column('data_quality', sa.String(length=20), nullable=False),
    sa.Column('source_metadata', sa.JSON(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_market_ticks_instrument_id_instruments')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_market_ticks'))
    )
    op.create_index('ix_ticks_instr_time', 'market_ticks', ['instrument_id', 'event_timestamp'], unique=False)
    op.create_table('strategies',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('archived', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_strategies_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_strategies'))
    )
    op.create_table('trading_accounts',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('alias', sa.String(length=80), nullable=False),
    sa.Column('account_type', sa.String(length=30), nullable=False),
    sa.Column('broker', sa.String(length=120), nullable=True),
    sa.Column('account_number_masked', sa.String(length=40), nullable=True),
    sa.Column('currency', sa.String(length=10), nullable=False),
    sa.Column('credential_ref', sa.String(length=200), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_trading_accounts_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_trading_accounts'))
    )
    op.create_table('orders',
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('instrument_id', sa.Uuid(), nullable=False),
    sa.Column('side', sa.String(length=4), nullable=False),
    sa.Column('order_type', sa.String(length=20), nullable=False),
    sa.Column('volume', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('requested_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('executed_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('provider_order_id', sa.String(length=80), nullable=True),
    sa.Column('idempotency_key', sa.String(length=80), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['trading_accounts.id'], name=op.f('fk_orders_account_id_trading_accounts')),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_orders_instrument_id_instruments')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_orders')),
    sa.UniqueConstraint('idempotency_key', name=op.f('uq_orders_idempotency_key'))
    )
    op.create_table('risk_configurations',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=True),
    sa.Column('risk_per_trade', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('daily_loss_limit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('weekly_loss_limit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('monthly_loss_limit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('maximum_drawdown', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('aggregate_risk_limit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('maximum_positions', sa.Integer(), nullable=True),
    sa.Column('maximum_leverage', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('enabled', sa.Boolean(), nullable=False),
    sa.Column('confirmed_by_owner_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['trading_accounts.id'], name=op.f('fk_risk_configurations_account_id_trading_accounts')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_risk_configurations_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_risk_configurations'))
    )
    op.create_table('strategy_versions',
    sa.Column('strategy_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('source_type', sa.String(length=20), nullable=False),
    sa.Column('source_code', sa.Text(), nullable=True),
    sa.Column('definition', sa.JSON(), nullable=False),
    sa.Column('validation_status', sa.String(length=20), nullable=False),
    sa.Column('execution_mode', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], name=op.f('fk_strategy_versions_strategy_id_strategies')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_strategy_versions')),
    sa.UniqueConstraint('strategy_id', 'version', name=op.f('uq_strategy_versions_strategy_id'))
    )
    op.create_table('trading_signals',
    sa.Column('strategy_id', sa.Uuid(), nullable=False),
    sa.Column('instrument_id', sa.Uuid(), nullable=False),
    sa.Column('direction', sa.String(length=5), nullable=False),
    sa.Column('entry_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expiration', sa.DateTime(timezone=True), nullable=True),
    sa.Column('confidence', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('reasons', sa.JSON(), nullable=True),
    sa.Column('validation_status', sa.String(length=20), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_trading_signals_instrument_id_instruments')),
    sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], name=op.f('fk_trading_signals_strategy_id_strategies')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_trading_signals'))
    )


def downgrade() -> None:
    op.drop_table('trading_signals')
    op.drop_table('strategy_versions')
    op.drop_table('risk_configurations')
    op.drop_table('orders')
    op.drop_table('trading_accounts')
    op.drop_table('strategies')
    op.drop_index('ix_ticks_instr_time', table_name='market_ticks')
    op.drop_table('market_ticks')
    op.drop_table('audit_logs')
    op.drop_table('users')
    op.drop_table('instruments')
