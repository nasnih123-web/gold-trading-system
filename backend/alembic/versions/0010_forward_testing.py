"""Increment 6: forward testing - forward_runs, forward_decisions (hash-chained, one per run and bar), forward_trades.

Revision ID: 0010_forward_testing
Revises: 0009_chart_builder
Create Date: 2026-12-22

New tables only. Runs on SQLite (desktop) and PostgreSQL.
"""
import sqlalchemy as sa
from alembic import op

revision = '0010_forward_testing'
down_revision = '0009_chart_builder'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('forward_runs',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('mode', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('strategy_id', sa.Uuid(), nullable=False),
    sa.Column('strategy_version_id', sa.Uuid(), nullable=False),
    sa.Column('strategy_version', sa.Integer(), nullable=False),
    sa.Column('strategy_definition_sha256', sa.String(length=64), nullable=False),
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('timeframe', sa.String(length=5), nullable=False),
    sa.Column('provider_id', sa.String(length=40), nullable=True),
    sa.Column('dataset_id', sa.Uuid(), nullable=True),
    sa.Column('data_source', sa.String(length=200), nullable=False),
    sa.Column('data_class', sa.String(length=20), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('config', sa.JSON(), nullable=False),
    sa.Column('config_sha256', sa.String(length=64), nullable=False),
    sa.Column('engine_version', sa.String(length=60), nullable=False),
    sa.Column('initial_equity', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('cursor_bar_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('state', sa.JSON(), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('chain_sha256', sa.String(length=64), nullable=False),
    sa.Column('lock_version', sa.Integer(), server_default='0', nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('stopped_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_step_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['trading_accounts.id'], name=op.f('fk_forward_runs_account_id_trading_accounts')),
    sa.ForeignKeyConstraint(['dataset_id'], ['market_datasets.id'], name=op.f('fk_forward_runs_dataset_id_market_datasets')),
    sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], name=op.f('fk_forward_runs_strategy_id_strategies')),
    sa.ForeignKeyConstraint(['strategy_version_id'], ['strategy_versions.id'], name=op.f('fk_forward_runs_strategy_version_id_strategy_versions')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_forward_runs_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_forward_runs'))
    )
    op.create_index('ix_forward_runs_user', 'forward_runs', ['user_id', 'created_at'], unique=False)
    op.create_table('forward_decisions',
    sa.Column('run_id', sa.Uuid(), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('bar_time', sa.DateTime(timezone=True), nullable=False),
    sa.Column('bar_close_time', sa.DateTime(timezone=True), nullable=False),
    sa.Column('bar', sa.JSON(), nullable=False),
    sa.Column('data_source', sa.String(length=200), nullable=False),
    sa.Column('data_class', sa.String(length=20), nullable=False),
    sa.Column('action', sa.String(length=20), nullable=False),
    sa.Column('reasons', sa.JSON(), nullable=False),
    sa.Column('reference_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('outcome', sa.String(length=20), nullable=False),
    sa.Column('outcome_detail', sa.Text(), nullable=True),
    sa.Column('executed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('order_id', sa.Uuid(), nullable=True),
    sa.Column('prev_sha256', sa.String(length=64), nullable=False),
    sa.Column('record_sha256', sa.String(length=64), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_forward_decisions_order_id_orders')),
    sa.ForeignKeyConstraint(['run_id'], ['forward_runs.id'], name=op.f('fk_forward_decisions_run_id_forward_runs'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_forward_decisions')),
    sa.UniqueConstraint('run_id', 'bar_time', name='uq_forward_decisions_run_bar'),
    sa.UniqueConstraint('run_id', 'seq', name='uq_forward_decisions_run_seq')
    )
    op.create_table('forward_trades',
    sa.Column('run_id', sa.Uuid(), nullable=False),
    sa.Column('entry_decision_id', sa.Uuid(), nullable=False),
    sa.Column('exit_decision_id', sa.Uuid(), nullable=True),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('position_id', sa.Uuid(), nullable=False),
    sa.Column('side', sa.String(length=4), nullable=False),
    sa.Column('volume', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('entry_time', sa.DateTime(timezone=True), nullable=False),
    sa.Column('entry_price', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('entry_reference', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('entry_spread', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('entry_slippage', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('exit_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('exit_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('exit_spread', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('exit_slippage', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('exit_reason', sa.String(length=20), nullable=True),
    sa.Column('gross_pnl', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('commission', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('swap', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('spread_cost', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('net_pnl', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('equity_before', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('bars_held', sa.Integer(), nullable=False),
    sa.Column('record_sha256', sa.String(length=64), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['entry_decision_id'], ['forward_decisions.id'], name=op.f('fk_forward_trades_entry_decision_id_forward_decisions')),
    sa.ForeignKeyConstraint(['exit_decision_id'], ['forward_decisions.id'], name=op.f('fk_forward_trades_exit_decision_id_forward_decisions')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_forward_trades_order_id_orders')),
    sa.ForeignKeyConstraint(['position_id'], ['positions.id'], name=op.f('fk_forward_trades_position_id_positions')),
    sa.ForeignKeyConstraint(['run_id'], ['forward_runs.id'], name=op.f('fk_forward_trades_run_id_forward_runs'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_forward_trades')),
    sa.UniqueConstraint('entry_decision_id', name='uq_forward_trades_entry_decision')
    )
    op.create_index('ix_forward_trades_run', 'forward_trades', ['run_id', 'entry_time'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_forward_trades_run', table_name='forward_trades')
    op.drop_table('forward_trades')
    op.drop_table('forward_decisions')
    op.drop_index('ix_forward_runs_user', table_name='forward_runs')
    op.drop_table('forward_runs')
