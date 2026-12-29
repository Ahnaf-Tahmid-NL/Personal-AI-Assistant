"""add max_reply_characters to user_roles

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-29 20:19:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'user_roles',
        sa.Column(
            'max_reply_characters',
            sa.Integer(),
            nullable=True,
            server_default='1500',
        ),
    )

    op.execute(
        """
        UPDATE user_roles
        SET max_reply_characters = CASE role
            WHEN 'free' THEN 1500
            WHEN 'tier-1' THEN 5000
            WHEN 'tier-2' THEN 15000
            WHEN 'admin' THEN 15000
            ELSE 1500
        END
        """
    )

    op.alter_column(
        'user_roles',
        'max_reply_characters',
        existing_type=sa.Integer(),
        nullable=False,
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column('user_roles', 'max_reply_characters')
