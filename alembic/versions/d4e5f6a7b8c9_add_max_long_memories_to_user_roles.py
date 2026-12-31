"""add max_long_memories to user_roles

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-30 19:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, Sequence[str], None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'user_roles',
        sa.Column(
            'max_long_memories',
            sa.Integer(),
            nullable=True,
            server_default='8',
        ),
    )

    op.execute(
        """
        UPDATE user_roles
        SET max_long_memories = CASE role
            WHEN 'free' THEN 8
            WHEN 'tier-1' THEN 16
            WHEN 'tier-2' THEN 32
            WHEN 'admin' THEN 32
            ELSE 8
        END
        """
    )

    op.alter_column(
        'user_roles',
        'max_long_memories',
        existing_type=sa.Integer(),
        nullable=False,
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column('user_roles', 'max_long_memories')
