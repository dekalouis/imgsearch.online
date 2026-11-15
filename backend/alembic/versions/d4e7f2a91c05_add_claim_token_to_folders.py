"""add claim_token to folders

Revision ID: d4e7f2a91c05
Revises: c3f9a1d82b74
Create Date: 2026-03-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e7f2a91c05'
down_revision: Union[str, None] = 'c3f9a1d82b74'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'folders',
        sa.Column(
            'claim_token',
            sa.Uuid(),
            server_default=sa.text('gen_random_uuid()'),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column('folders', 'claim_token')
