"""fix partial enum uppercase

Revision ID: h1a2b3c4d5e6
Revises: g3b5d4e16f29
Create Date: 2026-04-12 00:01:00.000000

"""
from alembic import op

revision = 'h1a2b3c4d5e6'
down_revision = 'g3b5d4e16f29'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The initial migration created folderstatus with uppercase labels (PENDING, PROCESSING,
    # READY, ERROR). SQLAlchemy uses the enum member .name (uppercase) as the DB label.
    # A previous migration incorrectly added lowercase 'partial'; add the correct uppercase
    # 'PARTIAL' label here. IF NOT EXISTS makes this idempotent.
    op.execute("ALTER TYPE folderstatus ADD VALUE IF NOT EXISTS 'PARTIAL'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values; downgrade is a no-op.
    pass
