from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin
from app.models.enums import PlanType


class User(UUIDMixin, Base):
    __tablename__ = "users"

    clerk_id: Mapped[str] = mapped_column(String, unique=True, index=True)
    email: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String, default="")
    plan: Mapped[PlanType] = mapped_column(default=PlanType.FREE)
    # DEPRECATED: Stripe fields — kept for backward compatibility with existing Stripe subscribers
    stripe_customer_id: Mapped[str | None] = mapped_column(String, nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # LemonSqueezy fields
    lemonsqueezy_subscription_id: Mapped[str | None] = mapped_column(String, nullable=True)
    lemonsqueezy_customer_id: Mapped[str | None] = mapped_column(String, nullable=True)
    pro_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pro_renews_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    folders = relationship("Folder", back_populates="user", lazy="selectin")
