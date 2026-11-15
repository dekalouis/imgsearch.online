"""change embedding dim 768 to 1024

Revision ID: j3c5d4e6f8a9
Revises: i2b4c3d5e6f7
Create Date: 2026-05-03

Upgrades image embeddings from ViT-L/14 (768-dim) to ViT-H/14 (1024-dim).
pgvector cannot cast between vector dimensions with existing rows, so all
embeddings are dropped. Every folder must be reindexed after this migration.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "j3c5d4e6f8a9"
down_revision: Union[str, None] = "i2b4c3d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop all existing embeddings — incompatible with the new dimension.
    # Folders remain intact; reindex via the /reindex endpoint per folder.
    op.execute("TRUNCATE TABLE image_embeddings")
    op.execute("ALTER TABLE image_embeddings ALTER COLUMN embedding TYPE vector(1024)")


def downgrade() -> None:
    op.execute("TRUNCATE TABLE image_embeddings")
    op.execute("ALTER TABLE image_embeddings ALTER COLUMN embedding TYPE vector(768)")
