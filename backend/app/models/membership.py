from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import SubscriptionStatus
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MembershipPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Database-configurable membership plans and entitlements."""

    __tablename__ = "membership_plans"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    role_scope: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    monthly_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    billing_interval_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    entitlements_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class UserMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User subscription record bound to a role_scope (OWNER or RENTER)."""

    __tablename__ = "user_memberships"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("membership_plans.id", ondelete="RESTRICT"),
        nullable=False,
    )
    role_scope: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=SubscriptionStatus.ACTIVE.value,
        index=True,
        nullable=False,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    plan: Mapped["MembershipPlan"] = relationship()
