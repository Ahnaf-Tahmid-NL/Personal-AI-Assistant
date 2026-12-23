"""add subscription tiers and user message limits

Revision ID: a1b2c3d4e5f6
Revises: f0d026b95585
Create Date: 2026-12-23 15:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f0d026b95585'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column(
            'subscription',
            sa.String(length=50),
            server_default=sa.text("'free'"),
            nullable=False,
        ),
    )

    op.create_table(
        'subscription_tiers',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('message_limit', sa.Integer(), nullable=False),
        sa.Column(
            'limit_period',
            sa.String(length=20),
            server_default=sa.text("'daily'"),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )

    op.execute(
        """
        INSERT INTO subscription_tiers (name, message_limit, limit_period)
        VALUES
            ('free', 8, 'per_conversation'),
            ('tier-1', 20, 'daily'),
            ('tier-2', 50, 'daily')
        """
    )

    op.create_table(
        'user_message_limits',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column(
            'message_count',
            sa.Integer(),
            server_default=sa.text('0'),
            nullable=False,
        ),
        sa.Column(
            'last_reset_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index(
        op.f('ix_user_message_limits_user_id'),
        'user_message_limits',
        ['user_id'],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_user_message_limits_user_id'),
        table_name='user_message_limits',
    )
    op.drop_table('user_message_limits')
    op.drop_table('subscription_tiers')
    op.drop_column('users', 'subscription')
