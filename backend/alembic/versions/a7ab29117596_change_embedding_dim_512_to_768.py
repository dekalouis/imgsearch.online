"""change_embedding_dim_512_to_768

Revision ID: a7ab29117596
Revises: 1afbe0e3e83a
Create Date: 2026-03-19 14:15:00.658952

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a7ab29117596'
down_revision: Union[str, None] = '1afbe0e3e83a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE image_embeddings ALTER COLUMN embedding TYPE vector(768)")


def downgrade() -> None:
    op.execute("ALTER TABLE image_embeddings ALTER COLUMN embedding TYPE vector(512)")
