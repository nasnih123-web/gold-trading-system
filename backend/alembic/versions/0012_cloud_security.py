"""Increment 9: cloud & multi-user security.

* users: password_changed_at, TOTP MFA columns (secret encrypted by the application).
* user_sessions: last_seen_at (idle expiry), ip, user_agent (device list), revoke_reason, mfa.
* auth_rate_limits: login rate-limit counters shared by all workers.
* orders: user_id (backfilled from trading_accounts) and the idempotency key unique per user instead of globally
  (KNOWN_ISSUES #43).
* audit_logs: append-only at the database level - triggers refuse UPDATE and DELETE (PostgreSQL and SQLite).

Revision ID: 0012_cloud_security
Revises: 0011_live_readiness
Create Date: 2026-12-22
"""
import sqlalchemy as sa
from alembic import op

revision = '0012_cloud_security'
down_revision = '0011_live_readiness'
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)

PG_FN = """
CREATE OR REPLACE FUNCTION gts_audit_logs_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only (% refused)', TG_OP USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql
"""


def upgrade() -> None:
    op.create_table('auth_rate_limits',
    sa.Column('key', sa.String(length=120), nullable=False),
    sa.Column('window_start', TS, nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_auth_rate_limits'))
    )
    with op.batch_alter_table('users') as b:
        b.add_column(sa.Column('password_changed_at', TS, nullable=True))
        b.add_column(sa.Column('totp_secret_enc', sa.Text(), nullable=True))
        b.add_column(sa.Column('totp_enabled', sa.Boolean(), server_default='0', nullable=False))
        b.add_column(sa.Column('totp_last_step', sa.Integer(), nullable=True))
    with op.batch_alter_table('user_sessions') as b:
        b.add_column(sa.Column('last_seen_at', TS, nullable=True))
        b.add_column(sa.Column('ip', sa.String(length=64), nullable=True))
        b.add_column(sa.Column('user_agent', sa.String(length=200), nullable=True))
        b.add_column(sa.Column('revoke_reason', sa.String(length=40), nullable=True))
        b.add_column(sa.Column('mfa', sa.Boolean(), server_default='0', nullable=False))

    # orders.user_id: add nullable, backfill from the owning account, then enforce NOT NULL + per-user uniqueness.
    with op.batch_alter_table('orders') as b:
        b.add_column(sa.Column('user_id', sa.Uuid(), nullable=True))
    op.execute("UPDATE orders SET user_id = (SELECT trading_accounts.user_id FROM trading_accounts "
               "WHERE trading_accounts.id = orders.account_id)")
    with op.batch_alter_table('orders') as b:
        b.alter_column('user_id', existing_type=sa.Uuid(), nullable=False)
        b.drop_constraint('uq_orders_idempotency_key', type_='unique')
        b.create_unique_constraint('uq_orders_user_idempotency_key', ['user_id', 'idempotency_key'])
        b.create_foreign_key('fk_orders_user_id_users', 'users', ['user_id'], ['id'])

    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute(PG_FN)
        op.execute("CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs "
                   "FOR EACH ROW EXECUTE FUNCTION gts_audit_logs_append_only()")
    else:
        op.execute("CREATE TRIGGER audit_logs_no_update BEFORE UPDATE ON audit_logs "
                   "BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only (UPDATE refused)'); END")
        op.execute("CREATE TRIGGER audit_logs_no_delete BEFORE DELETE ON audit_logs "
                   "BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only (DELETE refused)'); END")


DUPLICATE_KEYS_SQL = (
    "SELECT idempotency_key, COUNT(*) AS n FROM orders GROUP BY idempotency_key HAVING COUNT(*) > 1 ORDER BY idempotency_key"
)


def downgrade() -> None:
    bind = op.get_bind()
    # Review N4: the downgrade restores a GLOBAL unique key on orders.idempotency_key. Since 0012 two users may use the
    # same key (KNOWN_ISSUES #43), so re-creating it would fail half-way. Refuse up front, before anything is changed,
    # and say how to resolve it. Order rows are never rewritten or deleted by a migration.
    dups = bind.execute(sa.text(DUPLICATE_KEYS_SQL)).fetchall()
    if dups:
        sample = ", ".join(f"{r[0]!r} x{r[1]}" for r in dups[:5])
        raise RuntimeError(
            f"Cannot downgrade 0012_cloud_security: {len(dups)} idempotency key(s) are used by more than one order "
            f"({sample}{', ...' if len(dups) > 5 else ''}). Before 0012 the key was unique across all users. Resolve "
            "the duplicates first (e.g. restore a pre-upgrade backup, or give the later orders a new unique key after "
            "reviewing them), then run the downgrade again. Nothing was changed by this attempt of 0012."
        )
    if bind.dialect.name == 'postgresql':
        op.execute("DROP TRIGGER IF EXISTS audit_logs_append_only ON audit_logs")
        op.execute("DROP FUNCTION IF EXISTS gts_audit_logs_append_only()")
    else:
        op.execute("DROP TRIGGER IF EXISTS audit_logs_no_update")
        op.execute("DROP TRIGGER IF EXISTS audit_logs_no_delete")
    with op.batch_alter_table('orders') as b:
        b.drop_constraint('fk_orders_user_id_users', type_='foreignkey')
        b.drop_constraint('uq_orders_user_idempotency_key', type_='unique')
        b.create_unique_constraint('uq_orders_idempotency_key', ['idempotency_key'])
        b.drop_column('user_id')
    with op.batch_alter_table('user_sessions') as b:
        for c in ('mfa', 'revoke_reason', 'user_agent', 'ip', 'last_seen_at'):
            b.drop_column(c)
    with op.batch_alter_table('users') as b:
        for c in ('totp_last_step', 'totp_enabled', 'totp_secret_enc', 'password_changed_at'):
            b.drop_column(c)
    op.drop_table('auth_rate_limits')
