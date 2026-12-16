from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import (
    AdminPermissionScope,
    ChatMessageType,
    ChatReportStatus,
    DeliveryConversationStatus,
    NotificationCategory,
    ReviewModerationStatus,
    ReviewSubjectRole,
    SecurityEventSeverity,
    VerificationScope,
    VerificationStatus,
)

# ---------------------------------------------------------------------------
# Unified Profile, Reputation & Privacy Controls
# ---------------------------------------------------------------------------


class RoleReputationStatsOut(BaseModel):
    """Role-specific reputation and activity metrics."""

    role: ReviewSubjectRole
    completed_count: int = 0
    active_listings_count: int = 0
    cancelled_count: int = 0
    response_rate_pct: float | None = None
    average_rating: float | None = None
    review_count: int = 0
    category_averages: dict[str, float] = Field(default_factory=dict)


class PublicReviewSummaryOut(BaseModel):
    """Sanitized public review card on a user's public profile (never leaks private rental info)."""

    id: UUID
    reviewer_name: str
    reviewer_role: str
    reviewee_role: ReviewSubjectRole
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
    created_at: datetime


class PublicProfileOut(BaseModel):
    """Explicitly allow-listed public profile (strictly excludes email, phone, address, KYC)."""

    user_id: UUID
    display_name: str
    bio: str | None = None
    city: str | None = None
    neighborhood: str | None = None
    avatar_url: str | None = None
    avatar_thumb_url: str | None = None
    member_since: datetime
    is_email_verified: bool
    is_phone_verified: bool
    is_identity_verified: bool
    owner_stats: RoleReputationStatsOut
    renter_stats: RoleReputationStatsOut
    partner_stats: RoleReputationStatsOut | None = None
    reviews: list[PublicReviewSummaryOut] = Field(default_factory=list)


class ProfileDashboardOut(BaseModel):
    """Authenticated unified profile dashboard combining Owner, Renter, and Verification status."""

    user_id: UUID
    member_since: datetime
    active_memberships_count: int
    membership_labels: list[str] = Field(default_factory=list)
    owner_stats: RoleReputationStatsOut
    renter_stats: RoleReputationStatsOut
    partner_stats: RoleReputationStatsOut | None = None
    verification_statuses: dict[str, VerificationStatus] = Field(default_factory=dict)
    unread_notifications_count: int = 0


class AvatarUploadOut(BaseModel):
    """Uploaded avatar and thumbnail paths."""

    avatar_url: str
    avatar_thumb_url: str


class UserPreferencesOut(BaseModel):
    """Unified notification and privacy controls."""

    notify_rentals: bool
    notify_negotiations: bool
    notify_chat: bool
    notify_delivery: bool
    notify_reviews: bool
    notify_verifications: bool
    notify_disputes: bool
    show_read_receipts: bool
    quiet_mode_enabled: bool


class UserPreferencesUpdateRequest(BaseModel):
    """Update notification and privacy preferences."""

    notify_rentals: bool | None = None
    notify_negotiations: bool | None = None
    notify_chat: bool | None = None
    notify_delivery: bool | None = None
    notify_reviews: bool | None = None
    notify_verifications: bool | None = None
    notify_disputes: bool | None = None
    show_read_receipts: bool | None = None
    quiet_mode_enabled: bool | None = None


class DataExportOut(BaseModel):
    """Sanitized personal data export bundle."""

    id: UUID
    status: str
    created_at: datetime
    expires_at: datetime | None = None
    bundle: dict[str, Any] = Field(default_factory=dict)


class AccountDeletionRequest(BaseModel):
    """Request account deletion."""

    reason: str = Field(min_length=3, max_length=255)
    confirm_phrase: Literal["DELETE_MY_ACCOUNT"] = "DELETE_MY_ACCOUNT"


class AccountDeletionOut(BaseModel):
    """Confirmation of deletion request."""

    deletion_requested_at: datetime
    status: str
    message: str


# ---------------------------------------------------------------------------
# Identity & Verification Workflows
# ---------------------------------------------------------------------------


class UserVerificationOut(BaseModel):
    """Verification status record (never exposes raw storage object key)."""

    id: UUID
    user_id: UUID
    verification_scope: VerificationScope
    status: VerificationStatus
    document_type: str | None = None
    has_document: bool = False
    submitted_note: str | None = None
    rejection_reason: str | None = None
    reviewed_at: datetime | None = None
    retention_expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class VerificationPresignRequest(BaseModel):
    """Presign upload request for private identity document."""

    document_type: Literal["PASSPORT", "DRIVING_LICENSE", "NATIONAL_ID", "PARTNER_ID"]
    filename: str = Field(min_length=1, max_length=255)
    mime_type: Literal["image/jpeg", "image/png", "image/webp", "application/pdf"]
    file_size_bytes: int = Field(gt=0, le=5242880)


class VerificationPresignOut(BaseModel):
    """Short-lived private MinIO upload URL for identity verification."""

    verification_id: UUID
    upload_url: str
    expires_at: datetime
    required_headers: dict[str, str] = Field(default_factory=dict)


class VerificationSubmitRequest(BaseModel):
    """Submit uploaded verification document for trust moderation review."""

    verification_id: UUID
    submitted_note: str | None = Field(default=None, max_length=500)


class ContactVerifyRequest(BaseModel):
    """Initiate phone or email verification code."""

    scope: Literal["EMAIL", "PHONE"]


class ContactVerifyAckOut(BaseModel):
    """Acknowledgement for email/phone verification initiation."""

    scope: Literal["EMAIL", "PHONE"]
    expires_at: datetime
    dev_code: str | None = None
    message: str


class ContactVerifyConfirmRequest(BaseModel):
    """Confirm phone or email verification code."""

    scope: Literal["EMAIL", "PHONE"]
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class AdminVerificationAccessRequest(BaseModel):
    """Explicit reason required before generating private KYC document URL."""

    reason: str = Field(min_length=8, max_length=300)


class AdminVerificationDocumentUrlOut(BaseModel):
    """Short-lived presigned read URL for authorized trust review only."""

    verification_id: UUID
    download_url: str
    expires_at: datetime


class AdminVerificationDecisionRequest(BaseModel):
    """Admin review decision for identity or partner verification."""

    status: Literal["UNDER_REVIEW", "APPROVED", "REJECTED", "RESUBMISSION_REQUIRED"]
    rejection_reason: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)


# ---------------------------------------------------------------------------
# Delivery Partner In-App Chat
# ---------------------------------------------------------------------------


class ChatMessageOut(BaseModel):
    """Sanitized chat message in a delivery job conversation."""

    id: UUID
    conversation_id: UUID
    sender_id: UUID
    sender_name: str
    sender_role: str
    message_type: ChatMessageType
    body: str
    is_quick_reply: bool
    delivered_at: datetime | None = None
    created_at: datetime


class DeliveryConversationOut(BaseModel):
    """Delivery-job-scoped conversation metadata & unread counters."""

    id: UUID
    delivery_job_id: UUID
    job_code: str
    rental_id: UUID
    rental_code: str
    leg_type: str
    job_status: str
    status: DeliveryConversationStatus
    unread_count: int = 0
    is_blocked_by_me: bool = False
    is_read_only: bool = False
    retention_until: datetime | None = None
    online_participant_roles: list[str] = Field(default_factory=list)
    quick_replies: list[str] = Field(default_factory=list)
    messages: list[ChatMessageOut] = Field(default_factory=list)


class ChatMessageSendRequest(BaseModel):
    """Send text or quick-reply message inside a delivery conversation."""

    body: str = Field(min_length=1, max_length=1000)
    message_type: ChatMessageType = ChatMessageType.TEXT
    is_quick_reply: bool = False
    client_message_id: str | None = Field(default=None, max_length=64)


class ChatReportCreateRequest(BaseModel):
    """Report chat abuse and optionally block participant chat access."""

    message_id: UUID | None = None
    reason: str = Field(min_length=3, max_length=100)
    details: str | None = Field(default=None, max_length=1000)
    block_chat: bool = False


class ChatReportOut(BaseModel):
    """Delivery chat abuse report summary."""

    id: UUID
    conversation_id: UUID
    delivery_job_id: UUID
    rental_code: str
    message_id: UUID | None = None
    reported_by_user_id: UUID
    reason: str
    details: str | None = None
    block_chat: bool
    status: ChatReportStatus
    reviewed_by_admin_id: UUID | None = None
    resolution_notes: str | None = None
    created_at: datetime


class AdminChatTranscriptRequest(BaseModel):
    """Explicit investigation justification required to view private chat transcript."""

    reason: str = Field(min_length=8, max_length=300)


class AdminChatModerationRequest(BaseModel):
    """Admin decision on a reported chat thread."""

    status: Literal["REVIEWED", "ACTION_TAKEN", "DISMISSED"]
    resolution_notes: str | None = Field(default=None, max_length=1000)
    close_conversation: bool = False


# ---------------------------------------------------------------------------
# Unified Notifications
# ---------------------------------------------------------------------------


class NotificationOut(BaseModel):
    """Authenticated user notification entry (safe non-PII preview)."""

    id: UUID
    category: NotificationCategory
    title: str
    body: str
    entity_type: str | None = None
    entity_id: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationFeedOut(BaseModel):
    """Paginated notification list with unread count."""

    unread_count: int
    items: list[NotificationOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Admin Security Audit, Suspension & Observability
# ---------------------------------------------------------------------------


class SecurityEventOut(BaseModel):
    """Redacted security audit event for Admin Security view."""

    id: UUID
    user_id: UUID | None = None
    event_type: str
    severity: SecurityEventSeverity
    masked_ip: str | None = None
    request_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AdminUserSuspensionRequest(BaseModel):
    """Suspend or unsuspend an account with mandatory reason."""

    suspended: bool
    reason: str = Field(min_length=5, max_length=255)


class AdminScopeUpdateRequest(BaseModel):
    """Assign granular Admin permission tier cleanly."""

    admin_scope: AdminPermissionScope
    reason: str = Field(min_length=5, max_length=255)


class AdminRetentionRunOut(BaseModel):
    """Summary of retention purge run."""

    expired_notifications_deleted: int
    expired_chat_messages_redacted: int
    expired_kyc_objects_purged: int
    ran_at: datetime


class AdminReviewDetailOut(BaseModel):
    """Extended review record for Admin moderation."""

    id: UUID
    rental_id: UUID
    rental_code: str
    reviewer_name: str
    reviewee_name: str
    reviewer_role: str
    reviewee_role: str
    overall_rating: int
    comment: str
    moderation_status: ReviewModerationStatus
    moderation_notes: str | None = None
    created_at: datetime
