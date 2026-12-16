from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    ChatMessageType,
    ChatReportStatus,
    DeliveryConversationStatus,
    SecurityEventSeverity,
    VerificationStatus,
)
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserVerification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Account and identity verification workflows backed by private MinIO storage."""

    __tablename__ = "user_verifications"
    __table_args__ = (
        Index("ix_user_verifications_user_scope", "user_id", "verification_scope"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    verification_scope: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=VerificationStatus.PENDING.value,
        index=True,
        nullable=False,
    )
    document_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    document_object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    document_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    submitted_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewer_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    retention_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    purged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user = relationship("User", foreign_keys=[user_id])


class UserPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Notification and privacy preferences for a unified user account."""

    __tablename__ = "user_preferences"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    notify_rentals: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_negotiations: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_chat: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_delivery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_reviews: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_verifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_disputes: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    show_read_receipts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quiet_mode_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class DataExportRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audited personal data export request record."""

    __tablename__ = "data_export_requests"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(24), default="READY", nullable=False)
    bundle_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class DeliveryConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Delivery-job-scoped in-app chat conversation among Owner, Renter, and assigned Partner."""

    __tablename__ = "delivery_conversations"

    delivery_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    renter_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assigned_partner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        default=DeliveryConversationStatus.ACTIVE.value,
        index=True,
        nullable=False,
    )
    retention_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    owner_last_read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    renter_last_read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    partner_last_read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    blocked_user_ids_json: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )


class DeliveryChatMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Durable text message within a delivery job conversation."""

    __tablename__ = "delivery_chat_messages"
    __table_args__ = (
        Index("ix_delivery_chat_messages_conv_created", "conversation_id", "created_at"),
        UniqueConstraint(
            "conversation_id",
            "sender_id",
            "client_message_id",
            name="uq_delivery_chat_messages_idempotent",
        ),
    )

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_role: Mapped[str] = mapped_column(String(24), nullable=False)
    message_type: Mapped[str] = mapped_column(
        String(24),
        default=ChatMessageType.TEXT.value,
        nullable=False,
    )
    body: Mapped[str] = mapped_column(String(1000), nullable=False)
    client_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_quick_reply: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class DeliveryChatReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Abuse or policy report filed against a delivery job chat conversation or message."""

    __tablename__ = "delivery_chat_reports"

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("delivery_conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    message_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_chat_messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    reported_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    block_chat: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=ChatReportStatus.OPEN.value,
        index=True,
        nullable=False,
    )
    reviewed_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unified platform notification with read tracking, deduplication, and retention."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
        UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_user_dedupe"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class SecurityEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Redacted security and access audit event stream."""

    __tablename__ = "security_events"
    __table_args__ = (
        Index("ix_security_events_type_created", "event_type", "created_at"),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(
        String(16),
        default=SecurityEventSeverity.INFO.value,
        index=True,
        nullable=False,
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
