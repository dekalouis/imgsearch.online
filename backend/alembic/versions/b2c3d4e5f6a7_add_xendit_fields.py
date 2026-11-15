"""add xendit fields

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-04-03

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add Xendit fields to users table
    op.add_column("users", sa.Column("xendit_plan_id", sa.String(), nullable=True))
    op.add_column("users", sa.Column("xendit_customer_id", sa.String(), nullable=True))
    # Create Xendit webhook deduplication table
    op.create_table(
        "xendit_events",
        sa.Column("id", sa.String(), nullable=False),  # x-webhook-id header value
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Drop Paddle-specific columns and table
    op.drop_column("users", "paddle_subscription_id")
    op.drop_column("users", "paddle_customer_id")
    op.drop_table("paddle_events")


def downgrade() -> None:
    op.drop_table("xendit_events")
    op.drop_column("users", "xendit_customer_id")
    op.drop_column("users", "xendit_plan_id")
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
