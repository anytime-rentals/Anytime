from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import (
    ConditionStage,
    DisputeCategory,
    DisputeEventType,
    DisputeStatus,
    EvidenceCheckpointStatus,
    EvidenceMissingReason,
    EvidencePartyRole,
    EvidenceUploadStatus,
    ItemMediaType,
    ReviewModerationStatus,
    ReviewReportStatus,
)


class EvidenceRequirementConfigOut(BaseModel):
    """Configurable condition evidence policy limits."""

    id: UUID
    code: str
    name: str
    min_photo_count: int
    max_photo_count: int
    max_video_count: int
    max_file_size_bytes: int
    allowed_mime_types: list[str]
    upload_expiry_seconds: int
    is_default: bool
    is_active: bool


class EvidenceRequirementConfigUpdateRequest(BaseModel):
    """Admin update for condition evidence requirements."""

    min_photo_count: int | None = Field(default=None, ge=0, le=20)
    max_photo_count: int | None = Field(default=None, ge=1, le=50)
    max_video_count: int | None = Field(default=None, ge=0, le=10)
    max_file_size_bytes: int | None = Field(default=None, gt=0, le=104857600)
    allowed_mime_types: list[str] | None = None
    upload_expiry_seconds: int | None = Field(default=None, ge=30, le=3600)


class EvidencePresignRequest(BaseModel):
    """Request a short-lived presigned S3/MinIO upload URL for private condition evidence."""

    stage: ConditionStage
    media_type: ItemMediaType
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=128)
    file_size_bytes: int = Field(gt=0)
    captured_at: datetime | None = None
    description: str | None = Field(default=None, max_length=1000)
    condition_notes: str | None = Field(default=None, max_length=1000)
    accessories_notes: str | None = Field(default=None, max_length=1000)
    visible_defects_notes: str | None = Field(default=None, max_length=1000)
    is_append_only: bool = False
    dispute_id: UUID | None = None


class EvidencePresignOut(BaseModel):
    """Short-lived signed upload URL and metadata record ID (never logged)."""

    evidence_id: UUID
    object_key: str
    upload_url: str
    method: str
    required_headers: dict[str, str]
    expires_at: datetime
    upload_status: EvidenceUploadStatus


class EvidenceConfirmRequest(BaseModel):
    """Confirm upload completion (verified against S3/MinIO) or mark failed upload."""

    description: str | None = Field(default=None, max_length=1000)
    condition_notes: str | None = Field(default=None, max_length=1000)
    accessories_notes: str | None = Field(default=None, max_length=1000)
    visible_defects_notes: str | None = Field(default=None, max_length=1000)
    mark_failed: bool = False


class EvidenceDownloadUrlOut(BaseModel):
    """Short-lived signed download URL authorized per caller."""

    evidence_id: UUID
    download_url: str
    expires_at: datetime


class RentalEvidenceOut(BaseModel):
    """Private evidence metadata without leaking storage credentials or public URLs."""

    id: UUID
    rental_id: UUID
    checkpoint_id: UUID
    delivery_job_id: UUID | None = None
    submitted_by_user_id: UUID
    submitter_role: EvidencePartyRole
    stage: ConditionStage
    media_type: ItemMediaType
    safe_filename: str
    mime_type: str
    file_size_bytes: int
    upload_status: EvidenceUploadStatus
    upload_expires_at: datetime
    uploaded_at: datetime | None = None
    captured_at: datetime | None = None
    description: str | None = None
    condition_notes: str | None = None
    accessories_notes: str | None = None
    visible_defects_notes: str | None = None
    is_append_only: bool
    is_locked: bool
    created_at: datetime


class RentalEvidenceCheckpointOut(BaseModel):
    """Condition evidence checkpoint progress & audit summary for Owner/Renter/Admin."""

    id: UUID
    rental_id: UUID
    stage: ConditionStage
    status: EvidenceCheckpointStatus
    config_code: str
    min_photo_count: int
    max_photo_count: int
    max_video_count: int
    owner_submitted_at: datetime | None = None
    renter_submitted_at: datetime | None = None
    owner_locked_at: datetime | None = None
    renter_locked_at: datetime | None = None
    locked_at: datetime | None = None
    exception_reason: EvidenceMissingReason | None = None
    exception_reported_by_user_id: UUID | None = None
    exception_notes: str | None = None
    owner_uploaded_photos: int
    renter_uploaded_photos: int
    evidence_items: list[RentalEvidenceOut]


class EvidenceCheckpointExceptionRequest(BaseModel):
    """Record missing evidence or party refusal explicitly instead of fabricating completion."""

    reason: EvidenceMissingReason
    notes: str = Field(min_length=3, max_length=1000)


class EvidenceCleanupOut(BaseModel):
    """Result of cleaning up expired incomplete uploads."""

    expired_count: int


class RentalReviewCreateRequest(BaseModel):
    """Post-rental review submitted after rental reaches RETURNED."""

    target_role: Literal["OWNER", "RENTER", "DELIVERY_PARTNER"] | None = None
    delivery_job_id: UUID | None = None
    overall_rating: int = Field(ge=1, le=5)
    condition_rating: int | None = Field(default=None, ge=1, le=5)
    communication_rating: int | None = Field(default=None, ge=1, le=5)
    punctuality_rating: int | None = Field(default=None, ge=1, le=5)
    accuracy_rating: int | None = Field(default=None, ge=1, le=5)
    item_care_rating: int | None = Field(default=None, ge=1, le=5)
    timeliness_rating: int | None = Field(default=None, ge=1, le=5)
    professionalism_rating: int | None = Field(default=None, ge=1, le=5)
    item_handling_rating: int | None = Field(default=None, ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class RentalReviewOut(BaseModel):
    """Post-rental review (never exposes private dispute details)."""

    id: UUID
    rental_id: UUID
    rental_code: str
    item_id: UUID | None = None
    delivery_job_id: UUID | None = None
    reviewer_id: UUID
    reviewer_name: str
    reviewee_id: UUID
    reviewee_name: str
    reviewer_role: Literal["OWNER", "RENTER", "DELIVERY_PARTNER"]
    reviewee_role: Literal["OWNER", "RENTER", "DELIVERY_PARTNER"] = "OWNER"
    overall_rating: int
    condition_rating: int | None = None
    communication_rating: int | None = None
    punctuality_rating: int | None = None
    accuracy_rating: int | None = None
    item_care_rating: int | None = None
    timeliness_rating: int | None = None
    professionalism_rating: int | None = None
    item_handling_rating: int | None = None
    comment: str
    moderation_status: ReviewModerationStatus
    created_at: datetime


class ReviewReportCreateRequest(BaseModel):
    """Report an inappropriate review for admin moderation."""

    reason: str = Field(min_length=3, max_length=100)
    details: str | None = Field(default=None, max_length=1000)


class ReviewReportOut(BaseModel):
    """Review report summary for admin moderation queue."""

    id: UUID
    review_id: UUID
    reported_by_user_id: UUID
    reason: str
    details: str | None = None
    status: ReviewReportStatus
    reviewed_by_admin_id: UUID | None = None
    resolution_notes: str | None = None
    created_at: datetime


class AdminReviewModerationRequest(BaseModel):
    """Admin moderates a reported/published review."""

    moderation_status: ReviewModerationStatus
    moderation_notes: str | None = Field(default=None, max_length=1000)


class DisputeCreateRequest(BaseModel):
    """Owner or renter opens a dispute linked to a Rental ID."""

    rental_id: UUID
    delivery_job_id: UUID | None = None
    category: DisputeCategory
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=4000)
    evidence_ids: list[UUID] = Field(default_factory=list)


class DisputeMessageCreateRequest(BaseModel):
    """Add a message to a dispute thread (internal notes allowed for ADMIN only)."""

    message_text: str = Field(min_length=1, max_length=3000)
    is_internal_admin_note: bool = False


class DisputeAttachEvidenceRequest(BaseModel):
    """Attach PRE_HANDOVER, POST_RETURN, or append-only dispute evidence."""

    evidence_id: UUID
    notes: str | None = Field(default=None, max_length=500)


class DisputeMessageOut(BaseModel):
    """Dispute message entry."""

    id: UUID
    dispute_id: UUID
    sender_id: UUID
    sender_role: str
    message_text: str
    is_internal_admin_note: bool = False
    created_at: datetime


class DisputeEvidenceOut(BaseModel):
    """Evidence attached to a dispute."""

    id: UUID
    dispute_id: UUID
    evidence_id: UUID
    attached_by_user_id: UUID
    notes: str | None = None
    evidence: RentalEvidenceOut
    created_at: datetime


class DisputeEventOut(BaseModel):
    """Dispute audit history event."""

    id: UUID
    dispute_id: UUID
    actor_id: UUID | None = None
    event_type: DisputeEventType
    from_status: DisputeStatus | None = None
    to_status: DisputeStatus | None = None
    metadata: dict[str, Any]
    created_at: datetime


class DisputeOut(BaseModel):
    """Participant view of a dispute (strictly excludes internal admin notes)."""

    id: UUID
    dispute_code: str
    rental_id: UUID
    rental_code: str
    delivery_job_id: UUID | None = None
    opened_by_user_id: UUID
    against_user_id: UUID
    category: DisputeCategory
    title: str
    description: str
    status: DisputeStatus
    assigned_admin_id: UUID | None = None
    additional_info_requested_from: str | None = None
    additional_info_prompt: str | None = None
    resolution_summary: str | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    messages: list[DisputeMessageOut]
    evidence_links: list[DisputeEvidenceOut]
    events: list[DisputeEventOut]
    created_at: datetime
    updated_at: datetime


class AdminDisputeOut(DisputeOut):
    """Admin dispute view including internal notes & audit context."""

    internal_admin_notes: str | None = None
    resolved_by_admin_id: UUID | None = None


class AdminDisputeUpdateRequest(BaseModel):
    """Admin dispute status, assignment, info request, or resolution update."""

    status: DisputeStatus | None = None
    assigned_admin_id: UUID | None = None
    internal_admin_notes: str | None = Field(default=None, max_length=4000)
    additional_info_requested_from: Literal["OWNER", "RENTER", "BOTH"] | None = None
    additional_info_prompt: str | None = Field(default=None, max_length=2000)
    resolution_summary: str | None = Field(default=None, max_length=4000)
