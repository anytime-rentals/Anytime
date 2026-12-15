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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    DeliveryComplaintStatus,
    DeliveryLegStatus,
    DeliveryPricingMode,
)
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DeliveryPricingConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Database-configured delivery pricing rule (per city or global default)."""

    __tablename__ = "delivery_pricing_configs"
    __table_args__ = (
        CheckConstraint("base_pickup_fee_paise >= 0", name="pickup_fee_non_negative"),
        CheckConstraint("base_return_fee_paise >= 0", name="return_fee_non_negative"),
        CheckConstraint("per_km_rate_paise >= 0", name="per_km_non_negative"),
        CheckConstraint("min_fee_paise >= 0", name="min_fee_non_negative"),
    )

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    pricing_mode: Mapped[str] = mapped_column(
        String(16), default=DeliveryPricingMode.DISTANCE.value, nullable=False
    )
    base_pickup_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    base_return_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    per_km_rate_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_fee_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DeliveryJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Independent pickup or return delivery job linked to a confirmed Rental ID."""

    __tablename__ = "delivery_jobs"
    __table_args__ = (
        UniqueConstraint("rental_id", "leg_type", name="uq_delivery_jobs_rental_leg"),
        CheckConstraint("delivery_fee_paise >= 0", name="job_fee_non_negative"),
    )

    job_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rental_code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    leg_type: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
        index=True,
        nullable=False,
    )

    assigned_partner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    offered_to_partner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    offer_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    service_area: Mapped[str] = mapped_column(String(150), nullable=False)
    origin_neighborhood: Mapped[str | None] = mapped_column(String(100), nullable=True)
    destination_neighborhood: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    origin_address: Mapped[str] = mapped_column(String(500), nullable=False)
    destination_address: Mapped[str] = mapped_column(String(500), nullable=False)
    estimated_distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)

    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    delivery_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    pricing_rule_code: Mapped[str] = mapped_column(String(64), nullable=False)

    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    collected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    in_transit_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    rental = relationship("Rental")
    assigned_partner = relationship("User", foreign_keys=[assigned_partner_id])
    offered_to_partner = relationship("User", foreign_keys=[offered_to_partner_id])
    events: Mapped[list["DeliveryJobEvent"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="DeliveryJobEvent.created_at.asc()",
    )
    complaints: Mapped[list["DeliveryComplaint"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class DeliveryJobOtp(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Separate hashed OTPs for COLLECTION and DELIVERY verification on delivery jobs."""

    __tablename__ = "delivery_job_otps"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    purpose: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    otp_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cooldown_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    invalidated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class DeliveryJobEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit trail of delivery job state transitions and assignment actions."""

    __tablename__ = "delivery_job_events"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    job: Mapped["DeliveryJob"] = relationship(back_populates="events")


class DeliveryComplaint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Delivery complaint submitted by owner/renter and reviewed by Admin."""

    __tablename__ = "delivery_complaints"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reported_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=DeliveryComplaintStatus.OPEN.value,
        index=True,
        nullable=False,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    job: Mapped["DeliveryJob"] = relationship(back_populates="complaints")


class AdminAuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable audit log of administrative actions."""

    __tablename__ = "admin_audit_logs"

    actor_admin_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
