"""Increment 9: user_secrets - per-user, Fernet-encrypted secrets for cloud deployments (GTS_SECRET_BACKEND=database).

Revision ID: 0013_user_secrets
Revises: 0012_cloud_security
Create Date: 2026-12-22
"""
import sqlalchemy as sa
from alembic import op

revision = '0013_user_secrets'
down_revision = '0012_cloud_security'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('user_secrets',
    sa.Column('user_key', sa.String(length=80), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('value_enc', sa.Text(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('user_key', 'name', name=op.f('pk_user_secrets'))
    )


def downgrade() -> None:
    op.drop_table('user_secrets')
