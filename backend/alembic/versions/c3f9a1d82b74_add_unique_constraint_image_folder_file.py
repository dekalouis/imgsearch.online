"""add unique constraint to image_embeddings folder_file

Revision ID: c3f9a1d82b74
Revises: 38231c134253
Create Date: 2026-03-26

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "c3f9a1d82b74"
down_revision: Union[str, None] = "38231c134253"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_image_folder_file",
        "image_embeddings",
        ["folder_id", "drive_file_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_image_folder_file", "image_embeddings", type_="unique")
