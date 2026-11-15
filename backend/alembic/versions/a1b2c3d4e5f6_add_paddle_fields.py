"""add paddle fields

Revision ID: a1b2c3d4e5f6
Revises: f2a4c3d05e18
Create Date: 2026-03-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "b9c2d4e6f8a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("paddle_customer_id", sa.String(), nullable=True))
    op.add_column("users", sa.Column("paddle_subscription_id", sa.String(), nullable=True))
    op.create_table(
        "paddle_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("paddle_events")
    op.drop_column("users", "paddle_subscription_id")
    op.drop_column("users", "paddle_customer_id")
