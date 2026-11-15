import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin
from app.models.enums import FolderStatus


class Folder(UUIDMixin, Base):
    __tablename__ = "folders"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    claim_token: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, nullable=False)
    drive_folder_id: Mapped[str] = mapped_column(String, index=True)
    name: Mapped[str] = mapped_column(String, default="")
    is_public: Mapped[bool] = mapped_column(default=False)
    status: Mapped[FolderStatus] = mapped_column(default=FolderStatus.PENDING)
    error_message: Mapped[str | None] = mapped_column(String, nullable=True)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    images_processed: Mapped[int] = mapped_column(Integer, default=0)
    last_indexed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_searched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user = relationship("User", back_populates="folders")
    images = relationship(
        "ImageEmbedding", back_populates="folder", cascade="all, delete-orphan", passive_deletes=True
    )
