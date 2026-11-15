"""add partial folder status

Revision ID: g3b5d4e16f29
Revises: d4e5f6a7b8c9
Create Date: 2026-04-12 00:00:00.000000

"""
from alembic import op

revision = 'g3b5d4e16f29'
down_revision = 'd4e5f6a7b8c9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE folderstatus ADD VALUE IF NOT EXISTS 'PARTIAL'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values; downgrade is a no-op.
    pass
