from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    DisputeStatus,
    EvidenceCheckpointStatus,
    EvidenceUploadStatus,
    ReviewModerationStatus,
    ReviewReportStatus,
)
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EvidenceRequirementConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable evidence requirements (photo/video caps, size, MIME types, upload TTL)."""

    __tablename__ = "evidence_requirement_configs"
    __table_args__ = (
        CheckConstraint("min_photo_count >= 0", name="ck_evidence_cfg_min_photo"),
        CheckConstraint("max_photo_count >= min_photo_count", name="ck_evidence_cfg_max_photo"),
        CheckConstraint("max_video_count >= 0", name="ck_evidence_cfg_max_video"),
        CheckConstraint("max_file_size_bytes > 0", name="ck_evidence_cfg_max_size"),
        CheckConstraint("upload_expiry_seconds > 0", name="ck_evidence_cfg_upload_ttl"),
    )

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    min_photo_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_photo_count: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    max_video_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_file_size_bytes: Mapped[int] = mapped_column(Integer, default=26214400, nullable=False)
    allowed_mime_types_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    upload_expiry_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RentalEvidenceCheckpoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks PRE_HANDOVER and POST_RETURN evidence completion and locking per rental."""

    __tablename__ = "rental_evidence_checkpoints"
    __table_args__ = (
        UniqueConstraint("rental_id", "stage", name="uq_evidence_checkpoints_rental_stage"),
    )

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=EvidenceCheckpointStatus.OPEN.value,
        index=True,
        nullable=False,
    )
    config_code: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    renter_submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    owner_locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    renter_locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    exception_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exception_reported_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    exception_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    rental = relationship("Rental")
    evidence_items: Mapped[list["RentalEvidence"]] = relationship(
        back_populates="checkpoint",
        cascade="all, delete-orphan",
        order_by="RentalEvidence.created_at.asc()",
    )


class RentalEvidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Private photo/video evidence metadata persisted in PostgreSQL (binary in S3/MinIO)."""

    __tablename__ = "rental_evidence"
    __table_args__ = (
        CheckConstraint("file_size_bytes >= 0", name="ck_rental_evidence_size_non_negative"),
    )

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    checkpoint_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_evidence_checkpoints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    delivery_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    submitted_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submitter_role: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    stage: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    safe_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    upload_status: Mapped[str] = mapped_column(
        String(24),
        default=EvidenceUploadStatus.PENDING_UPLOAD.value,
        index=True,
        nullable=False,
    )
    upload_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    accessories_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    visible_defects_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_append_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    checkpoint: Mapped["RentalEvidenceCheckpoint"] = relationship(
        back_populates="evidence_items"
    )
    submitted_by = relationship("User", foreign_keys=[submitted_by_user_id])


class RentalReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Post-rental review linked strictly to a RETURNED Rental ID."""

    __tablename__ = "rental_reviews"
    __table_args__ = (
        UniqueConstraint(
            "rental_id",
            "reviewer_id",
            "reviewee_role",
            name="uq_rental_reviews_rental_reviewer_role",
        ),
        CheckConstraint("reviewer_id <> reviewee_id", name="ck_rental_reviews_no_self"),
        CheckConstraint("overall_rating BETWEEN 1 AND 5", name="ck_rental_reviews_overall"),
        CheckConstraint(
            "condition_rating IS NULL OR condition_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_condition",
        ),
        CheckConstraint(
            "communication_rating IS NULL OR communication_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_communication",
        ),
        CheckConstraint(
            "punctuality_rating IS NULL OR punctuality_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_punctuality",
        ),
        CheckConstraint(
            "accuracy_rating IS NULL OR accuracy_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_accuracy",
        ),
        CheckConstraint(
            "item_care_rating IS NULL OR item_care_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_item_care",
        ),
        CheckConstraint(
            "timeliness_rating IS NULL OR timeliness_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_timeliness",
        ),
        CheckConstraint(
            "professionalism_rating IS NULL OR professionalism_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_professionalism",
        ),
        CheckConstraint(
            "item_handling_rating IS NULL OR item_handling_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_item_handling",
        ),
    )

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    delivery_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    reviewer_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewee_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_role: Mapped[str] = mapped_column(String(24), nullable=False)
    reviewee_role: Mapped[str] = mapped_column(
        String(24),
        default="OWNER",
        server_default="OWNER",
        index=True,
        nullable=False,
    )
    overall_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    condition_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    communication_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    punctuality_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accuracy_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    item_care_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timeliness_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    professionalism_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    item_handling_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    moderation_status: Mapped[str] = mapped_column(
        String(24),
        default=ReviewModerationStatus.PUBLISHED.value,
        index=True,
        nullable=False,
    )
    moderated_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    moderation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reviewer = relationship("User", foreign_keys=[reviewer_id])
    reviewee = relationship("User", foreign_keys=[reviewee_id])


class ReviewReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User report flagging an inappropriate rental review for admin moderation."""

    __tablename__ = "review_reports"
    __table_args__ = (
        UniqueConstraint("review_id", "reported_by_user_id", name="uq_review_report_user"),
    )

    review_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reported_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24),
        default=ReviewReportStatus.OPEN.value,
        index=True,
        nullable=False,
    )
    reviewed_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class RentalDispute(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured dispute linked to a Rental ID and condition evidence checkpoints."""

    __tablename__ = "rental_disputes"
    __table_args__ = (
        CheckConstraint(
            "opened_by_user_id <> against_user_id",
            name="ck_rental_disputes_distinct_parties",
        ),
    )

    dispute_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    delivery_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    opened_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    against_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=DisputeStatus.OPEN.value,
        index=True,
        nullable=False,
    )
    assigned_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    internal_admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_info_requested_from: Mapped[str | None] = mapped_column(String(24), nullable=True)
    additional_info_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_admin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rental = relationship("Rental")
    opened_by = relationship("User", foreign_keys=[opened_by_user_id])
    against_user = relationship("User", foreign_keys=[against_user_id])
    messages: Mapped[list["DisputeMessage"]] = relationship(
        back_populates="dispute",
        cascade="all, delete-orphan",
        order_by="DisputeMessage.created_at.asc()",
    )
    evidence_links: Mapped[list["DisputeEvidence"]] = relationship(
        back_populates="dispute",
        cascade="all, delete-orphan",
        order_by="DisputeEvidence.created_at.asc()",
    )
    events: Mapped[list["DisputeEvent"]] = relationship(
        back_populates="dispute",
        cascade="all, delete-orphan",
        order_by="DisputeEvent.created_at.asc()",
    )


class DisputeMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Messages inside a dispute thread (internal admin notes strictly filtered out)."""

    __tablename__ = "dispute_messages"

    dispute_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_disputes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    sender_role: Mapped[str] = mapped_column(String(24), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal_admin_note: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    dispute: Mapped["RentalDispute"] = relationship(back_populates="messages")


class DisputeEvidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Links PRE_HANDOVER, POST_RETURN, or append-only evidence items to a dispute."""

    __tablename__ = "dispute_evidence"
    __table_args__ = (
        UniqueConstraint("dispute_id", "evidence_id", name="uq_dispute_evidence_pair"),
    )

    dispute_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_disputes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    attached_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    dispute: Mapped["RentalDispute"] = relationship(back_populates="evidence_links")
    evidence: Mapped["RentalEvidence"] = relationship()


class DisputeEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable audit timeline of dispute actions and status transitions."""

    __tablename__ = "dispute_events"

    dispute_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_disputes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    dispute: Mapped["RentalDispute"] = relationship(back_populates="events")
