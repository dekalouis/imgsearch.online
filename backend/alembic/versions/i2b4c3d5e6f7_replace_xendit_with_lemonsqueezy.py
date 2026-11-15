"""replace xendit with lemonsqueezy

Revision ID: i2b4c3d5e6f7
Revises: h1a2b3c4d5e6
Create Date: 2026-04-23

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "i2b4c3d5e6f7"
down_revision: Union[str, None] = "h1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("lemonsqueezy_subscription_id", sa.String(), nullable=True))
    op.add_column("users", sa.Column("lemonsqueezy_customer_id", sa.String(), nullable=True))
    op.create_table(
        "lemonsqueezy_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.drop_column("users", "xendit_plan_id")
    op.drop_column("users", "xendit_customer_id")
    op.drop_table("xendit_events")
    op.drop_table("stripe_events")


def downgrade() -> None:
    op.drop_table("lemonsqueezy_events")
    op.drop_column("users", "lemonsqueezy_subscription_id")
    op.drop_column("users", "lemonsqueezy_customer_id")
    op.add_column("users", sa.Column("xendit_plan_id", sa.String(), nullable=True))
    op.add_column("users", sa.Column("xendit_customer_id", sa.String(), nullable=True))
    op.create_table(
        "xendit_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "stripe_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
