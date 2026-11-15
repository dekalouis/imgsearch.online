"""set null on folder user delete

Revision ID: b9c2d4e6f8a0
Revises: f2a4c3d05e18
Create Date: 2026-03-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b9c2d4e6f8a0'
down_revision: Union[str, None] = 'a3b8c1d4e7f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the old CASCADE constraint and replace with SET NULL so that
    # deleting a user's account does not cascade-delete folders that other
    # users have linked via user_folders.
    op.drop_constraint('folders_user_id_fkey', 'folders', type_='foreignkey')
    op.create_foreign_key(
        'folders_user_id_fkey',
        'folders', 'users',
        ['user_id'], ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    op.drop_constraint('folders_user_id_fkey', 'folders', type_='foreignkey')
    op.create_foreign_key(
        'folders_user_id_fkey',
        'folders', 'users',
        ['user_id'], ['id'],
        ondelete='CASCADE',
    )
