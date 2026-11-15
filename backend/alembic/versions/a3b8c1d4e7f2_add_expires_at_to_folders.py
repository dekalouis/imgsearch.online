"""add expires_at to folders

Revision ID: a3b8c1d4e7f2
Revises: f2a4c3d05e18
Create Date: 2026-03-28

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a3b8c1d4e7f2"
down_revision: Union[str, None] = "f2a4c3d05e18"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "folders",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Backfill: give existing anonymous folders a 3-day TTL from creation
    op.execute(
        "UPDATE folders SET expires_at = created_at + INTERVAL '3 days' WHERE user_id IS NULL"
    )


def downgrade() -> None:
    op.drop_column("folders", "expires_at")
