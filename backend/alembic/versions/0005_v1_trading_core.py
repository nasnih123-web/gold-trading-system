"""v1 trading core: contract profiles/units/currency, USER vs PROVIDER verification, FX rates, local users and
sessions, settings, notifications, AI usage, paper positions/orders/ledger, stored walk-forward runs.

Revision ID: 0005_v1_trading_core
Revises: 0004_market_datasets
Create Date: 2026-12-22

Existing tables are altered with batch operations so the same revision runs on SQLite (desktop default) and
PostgreSQL. Data migration (KNOWN_ISSUES #21): contract specs marked VERIFIED become USER_VERIFIED (they were
owner self-attestations); REAL datasets become verification=USER_DECLARED.
"""
import sqlalchemy as sa
from alembic import op

revision = "0005_v1_trading_core"
down_revision = "0004_market_datasets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('ai_requests',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('provider', sa.String(length=30), nullable=False),
    sa.Column('model', sa.String(length=120), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('prompt_tokens', sa.Integer(), nullable=True),
    sa.Column('completion_tokens', sa.Integer(), nullable=True),
    sa.Column('latency_ms', sa.Integer(), nullable=True),
    sa.Column('cost_usd', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_requests_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_requests'))
    )
    op.create_index('ix_ai_requests_user_created', 'ai_requests', ['user_id', 'created_at'], unique=False)
    op.create_table('app_settings',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('value', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_app_settings_user_id_users')),
    sa.PrimaryKeyConstraint('user_id', 'key', name=op.f('pk_app_settings'))
    )
    op.create_table('fx_rates',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('base', sa.String(length=10), nullable=False),
    sa.Column('quote', sa.String(length=10), nullable=False),
    sa.Column('rate', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('origin', sa.String(length=20), nullable=False),
    sa.Column('as_of', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_fx_rates_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fx_rates')),
    sa.UniqueConstraint('user_id', 'base', 'quote', name='uq_fx_rates_user_pair')
    )
    op.create_table('notifications',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('category', sa.String(length=30), nullable=False),
    sa.Column('severity', sa.String(length=10), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('data', sa.JSON(), nullable=True),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('delivered_telegram', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_notifications_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_notifications'))
    )
    op.create_index('ix_notifications_user_created', 'notifications', ['user_id', 'created_at'], unique=False)
    op.create_table('user_sessions',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('token_sha256', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_sessions_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_sessions')),
    sa.UniqueConstraint('token_sha256', name=op.f('uq_user_sessions_token_sha256'))
    )
    op.create_table('positions',
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('mode', sa.String(length=10), nullable=False),
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('side', sa.String(length=4), nullable=False),
    sa.Column('volume', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('entry_price', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('stop_loss', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('take_profit', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('close_price', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('realized_pnl', sa.Numeric(precision=28, scale=10), nullable=True),
    sa.Column('commission', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('close_reason', sa.String(length=30), nullable=True),
    sa.Column('strategy_id', sa.Uuid(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['trading_accounts.id'], name=op.f('fk_positions_account_id_trading_accounts')),
    sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], name=op.f('fk_positions_strategy_id_strategies')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_positions'))
    )
    op.create_index('ix_positions_account_status', 'positions', ['account_id', 'status'], unique=False)
    op.create_table('ledger_entries',
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('entry_type', sa.String(length=20), nullable=False),
    sa.Column('amount', sa.Numeric(precision=28, scale=10), nullable=False),
    sa.Column('currency', sa.String(length=10), nullable=False),
    sa.Column('data_source', sa.String(length=20), nullable=False),
    sa.Column('verification', sa.String(length=20), nullable=False),
    sa.Column('reference', sa.String(length=120), nullable=True),
    sa.Column('payment_method', sa.String(length=60), nullable=True),
    sa.Column('provider', sa.String(length=120), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('position_id', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['trading_accounts.id'], name=op.f('fk_ledger_entries_account_id_trading_accounts')),
    sa.ForeignKeyConstraint(['position_id'], ['positions.id'], name=op.f('fk_ledger_entries_position_id_positions')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ledger_entries'))
    )
    op.create_index('ix_ledger_account_time', 'ledger_entries', ['account_id', 'occurred_at'], unique=False)
    op.create_table('walkforward_runs',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('strategy_version_id', sa.Uuid(), nullable=True),
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('timeframe', sa.String(length=5), nullable=False),
    sa.Column('dataset_id', sa.Uuid(), nullable=True),
    sa.Column('data_class', sa.String(length=10), nullable=False),
    sa.Column('engine_version', sa.String(length=20), nullable=False),
    sa.Column('data_sha256', sa.String(length=64), nullable=False),
    sa.Column('config_sha256', sa.String(length=64), nullable=False),
    sa.Column('result_sha256', sa.String(length=64), nullable=False),
    sa.Column('config', sa.JSON(), nullable=False),
    sa.Column('result', sa.JSON(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['dataset_id'], ['market_datasets.id'], name=op.f('fk_walkforward_runs_dataset_id_market_datasets')),
    sa.ForeignKeyConstraint(['strategy_version_id'], ['strategy_versions.id'], name=op.f('fk_walkforward_runs_strategy_version_id_strategy_versions')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_walkforward_runs_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_walkforward_runs'))
    )

    with op.batch_alter_table("contract_specs") as b:
        b.add_column(sa.Column("profile", sa.String(length=60), nullable=False, server_default="default"))
        b.add_column(sa.Column("account_id", sa.Uuid(), nullable=True))
        b.add_column(sa.Column("unit", sa.String(length=10), nullable=False, server_default="LOT"))
        b.add_column(sa.Column("grams_per_unit", sa.Numeric(precision=28, scale=10), nullable=True))
        b.add_column(sa.Column("purity", sa.Numeric(precision=28, scale=10), nullable=True))
        b.add_column(sa.Column("tick_value_currency", sa.String(length=10), nullable=True))
        b.add_column(sa.Column("provider_source", sa.Text(), nullable=True))
        b.add_column(sa.Column("provider_verified_at", sa.DateTime(timezone=True), nullable=True))
        b.alter_column("verification", existing_type=sa.String(length=12), type_=sa.String(length=20), existing_nullable=False)
        b.drop_constraint("uq_contract_specs_user_symbol", type_="unique")
        b.create_unique_constraint("uq_contract_specs_user_symbol_profile", ["user_id", "symbol", "profile"])
        b.create_foreign_key("fk_contract_specs_account_id_trading_accounts", "trading_accounts", ["account_id"], ["id"])
    op.execute("UPDATE contract_specs SET verification = 'USER_VERIFIED' WHERE verification = 'VERIFIED'")

    with op.batch_alter_table("market_datasets") as b:
        b.add_column(sa.Column("verification", sa.String(length=20), nullable=False, server_default="NOT_APPLICABLE"))
    op.execute("UPDATE market_datasets SET verification = 'USER_DECLARED' WHERE data_class = 'REAL'")

    with op.batch_alter_table("orders") as b:
        b.add_column(sa.Column("mode", sa.String(length=10), nullable=False, server_default="PAPER"))
        b.add_column(sa.Column("symbol", sa.String(length=40), nullable=True))
        b.add_column(sa.Column("request_sha256", sa.String(length=64), nullable=True))
        b.add_column(sa.Column("reason", sa.Text(), nullable=True))
        b.add_column(sa.Column("strategy_id", sa.Uuid(), nullable=True))
        b.add_column(sa.Column("position_id", sa.Uuid(), nullable=True))
        b.add_column(sa.Column("filled_at", sa.DateTime(timezone=True), nullable=True))
        b.create_foreign_key("fk_orders_position_id_positions", "positions", ["position_id"], ["id"])
        b.create_foreign_key("fk_orders_strategy_id_strategies", "strategies", ["strategy_id"], ["id"])

    with op.batch_alter_table("risk_configurations") as b:
        b.add_column(sa.Column("consecutive_loss_limit", sa.Integer(), nullable=True))
    with op.batch_alter_table("trading_accounts") as b:
        b.add_column(sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()))
    with op.batch_alter_table("trading_signals") as b:
        b.add_column(sa.Column("strategy_version_id", sa.Uuid(), nullable=True))
        b.add_column(sa.Column("timeframe", sa.String(length=5), nullable=True))
        b.add_column(sa.Column("bar_time", sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column("data_class", sa.String(length=10), nullable=True))
        b.create_foreign_key("fk_trading_signals_strategy_version_id_strategy_versions", "strategy_versions",
                             ["strategy_version_id"], ["id"])
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("password_hash", sa.String(length=255), nullable=True))
        b.add_column(sa.Column("role", sa.String(length=20), nullable=False, server_default="owner"))


def downgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.drop_column("role")
        b.drop_column("password_hash")
    with op.batch_alter_table("trading_signals") as b:
        b.drop_constraint("fk_trading_signals_strategy_version_id_strategy_versions", type_="foreignkey")
        for c in ("data_class", "bar_time", "timeframe", "strategy_version_id"):
            b.drop_column(c)
    with op.batch_alter_table("trading_accounts") as b:
        b.drop_column("archived")
    with op.batch_alter_table("risk_configurations") as b:
        b.drop_column("consecutive_loss_limit")
    with op.batch_alter_table("orders") as b:
        b.drop_constraint("fk_orders_strategy_id_strategies", type_="foreignkey")
        b.drop_constraint("fk_orders_position_id_positions", type_="foreignkey")
        for c in ("filled_at", "position_id", "strategy_id", "reason", "request_sha256", "symbol", "mode"):
            b.drop_column(c)
    with op.batch_alter_table("market_datasets") as b:
        b.drop_column("verification")
    op.execute("UPDATE contract_specs SET verification = 'VERIFIED' WHERE verification IN ('USER_VERIFIED', 'PROVIDER_VERIFIED')")
    op.execute("DELETE FROM contract_specs WHERE profile <> 'default'")  # the old schema has one spec per symbol
    with op.batch_alter_table("contract_specs") as b:
        b.drop_constraint("fk_contract_specs_account_id_trading_accounts", type_="foreignkey")
        b.drop_constraint("uq_contract_specs_user_symbol_profile", type_="unique")
        b.create_unique_constraint("uq_contract_specs_user_symbol", ["user_id", "symbol"])
        b.alter_column("verification", existing_type=sa.String(length=20), type_=sa.String(length=12), existing_nullable=False)
        for c in ("provider_verified_at", "provider_source", "tick_value_currency", "purity", "grams_per_unit", "unit",
                  "account_id", "profile"):
            b.drop_column(c)
    op.drop_table('walkforward_runs')
    op.drop_index('ix_ledger_account_time', table_name='ledger_entries')
    op.drop_table('ledger_entries')
    op.drop_index('ix_positions_account_status', table_name='positions')
    op.drop_table('positions')
    op.drop_table('user_sessions')
    op.drop_index('ix_notifications_user_created', table_name='notifications')
    op.drop_table('notifications')
    op.drop_table('fx_rates')
    op.drop_table('app_settings')
    op.drop_index('ix_ai_requests_user_created', table_name='ai_requests')
    op.drop_table('ai_requests')
