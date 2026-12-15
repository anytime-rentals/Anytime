from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AvailabilityBlockReason, ItemMediaType
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Item(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Rental-only catalog listing owned by a unified ANYTIME user account."""

    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("daily_rate_paise > 0", name="daily_rate_positive"),
        CheckConstraint("security_deposit_paise >= 0", name="deposit_non_negative"),
        CheckConstraint("allows_self_pickup IS TRUE", name="self_pickup_always_true"),
        CheckConstraint("allows_self_return IS TRUE", name="self_return_always_true"),
    )

    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    category_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    subcategory_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    attributes_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    condition_summary: Mapped[str] = mapped_column(String(255), nullable=False)

    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    hourly_rate_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_rate_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    weekly_rate_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    security_deposit_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    neighborhood: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Kept strictly private to owner & confirmed rental participants/assigned active couriers.
    pickup_address: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Self-pickup and self-return are permanently available by product invariant.
    allows_self_pickup: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allows_delivery_pickup: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    allows_self_return: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allows_delivery_return: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    owner = relationship("User")
    category_rel = relationship("Category", foreign_keys=[category_id])
    subcategory_rel = relationship("Category", foreign_keys=[subcategory_id])
    media_items: Mapped[list["ItemMedia"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="ItemMedia.sort_order.asc()",
    )
    availability_blocks: Mapped[list["ItemAvailabilityBlock"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="ItemAvailabilityBlock.starts_at.asc()",
    )


class ItemMedia(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ordered image or video metadata attached to a rental listing."""

    __tablename__ = "item_media"

    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    media_url: Mapped[str] = mapped_column(String(500), nullable=False)
    object_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_type: Mapped[str] = mapped_column(
        String(16), default=ItemMediaType.IMAGE.value, nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    item: Mapped["Item"] = relationship(back_populates="media_items")


class ItemAvailabilityBlock(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unavailable time intervals for a rental item (owner blocks or confirmed rentals)."""

    __tablename__ = "item_availability_blocks"
    __table_args__ = (CheckConstraint("ends_at > starts_at", name="block_window_valid"),)

    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(
        String(32),
        default=AvailabilityBlockReason.OWNER_BLOCK.value,
        nullable=False,
    )
    rental_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    item: Mapped["Item"] = relationship(back_populates="availability_blocks")
