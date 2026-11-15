import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin


class ImageEmbedding(UUIDMixin, Base):
    __tablename__ = "image_embeddings"
    __table_args__ = (
        UniqueConstraint("folder_id", "drive_file_id", name="uq_image_folder_file"),
    )

    folder_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("folders.id", ondelete="CASCADE")
    )
    drive_file_id: Mapped[str] = mapped_column(String)
    filename: Mapped[str] = mapped_column(String)
    mime_type: Mapped[str] = mapped_column(String)
    thumbnail_r2_key: Mapped[str] = mapped_column(String, default="")
    preview_r2_key: Mapped[str] = mapped_column(String, default="")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    embedding = mapped_column(Vector(1024))

    folder = relationship("Folder", back_populates="images")
