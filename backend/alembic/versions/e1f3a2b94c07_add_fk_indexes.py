"""add foreign key indexes

Revision ID: e1f3a2b94c07
Revises: d4e7f2a91c05
Create Date: 2026-03-28

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "e1f3a2b94c07"
down_revision: Union[str, None] = "d4e7f2a91c05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_folders_user_id", "folders", ["user_id"])
    op.create_index("ix_user_folders_user_id", "user_folders", ["user_id"])
    op.create_index("ix_user_folders_folder_id", "user_folders", ["folder_id"])
    op.create_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])
    op.create_index("ix_chat_sessions_folder_id", "chat_sessions", ["folder_id"])
    op.create_index("ix_image_embeddings_folder_id", "image_embeddings", ["folder_id"])
    op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_folders_user_id", "folders")
    op.drop_index("ix_user_folders_user_id", "user_folders")
    op.drop_index("ix_user_folders_folder_id", "user_folders")
    op.drop_index("ix_chat_sessions_user_id", "chat_sessions")
    op.drop_index("ix_chat_sessions_folder_id", "chat_sessions")
    op.drop_index("ix_image_embeddings_folder_id", "image_embeddings")
    op.drop_index("ix_chat_messages_session_id", "chat_messages")
