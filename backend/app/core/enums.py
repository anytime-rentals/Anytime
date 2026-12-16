from enum import StrEnum


class AccountCapability(StrEnum):
    """Capabilities available on every standard ANYTIME user account."""

    OWNER = "OWNER"
    RENTER = "RENTER"


class UserRole(StrEnum):
    """Granular RBAC roles assignable to user accounts."""

    OWNER = "OWNER"
    RENTER = "RENTER"
    DELIVERY_PARTNER = "DELIVERY_PARTNER"
    ADMIN = "ADMIN"


class DeliveryApprovalStatus(StrEnum):
    """Onboarding status for delivery partners."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class PlatformRole(StrEnum):
    """Top-level platform access roles."""

    USER = "USER"
    DELIVERY_PARTNER = "DELIVERY_PARTNER"
    ADMIN = "ADMIN"


class FulfillmentMode(StrEnum):
    """Independent fulfillment option for pickup and return legs."""

    SELF = "SELF"
    DELIVERY = "DELIVERY"


class RentalStatus(StrEnum):
    """Canonical rental lifecycle states."""

    CONFIRMED = "CONFIRMED"
    PICKUP_PENDING = "PICKUP_PENDING"
    ACTIVE = "ACTIVE"
    RETURN_PENDING = "RETURN_PENDING"
    RETURNED = "RETURNED"
    COMPLETED = "COMPLETED"
    DISPUTED = "DISPUTED"
    CANCELLED = "CANCELLED"


class NegotiationStatus(StrEnum):
    """Lifecycle states for a rental negotiation thread."""

    REQUESTED = "REQUESTED"
    NEGOTIATING = "NEGOTIATING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class OfferStatus(StrEnum):
    """Immutable state of an individual negotiation offer or counter-offer."""

    PENDING = "PENDING"
    SUPERSEDED = "SUPERSEDED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class AuthOtpPurpose(StrEnum):
    """Strict OTP scope: authentication verification only (never physical handovers)."""

    REGISTRATION_VERIFICATION = "REGISTRATION_VERIFICATION"
    LOGIN_VERIFICATION = "LOGIN_VERIFICATION"


class HandoverType(StrEnum):
    """Canonical physical handover verification scenarios across SELF and DELIVERY legs."""

    SELF_PICKUP = "SELF_PICKUP"
    SELF_RETURN = "SELF_RETURN"
    DELIVERY_PICKUP_COLLECTION = "DELIVERY_PICKUP_COLLECTION"
    DELIVERY_PICKUP_DROPOFF = "DELIVERY_PICKUP_DROPOFF"
    DELIVERY_RETURN_COLLECTION = "DELIVERY_RETURN_COLLECTION"
    DELIVERY_RETURN_DROPOFF = "DELIVERY_RETURN_DROPOFF"


class HandoverVerificationStatus(StrEnum):
    """Lifecycle states of an In-App Handover Code record."""

    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    EXPIRED = "EXPIRED"
    LOCKED = "LOCKED"
    SUPERSEDED = "SUPERSEDED"
    CANCELLED = "CANCELLED"


class RentalEventType(StrEnum):
    """Auditable rental lifecycle event categories."""

    RENTAL_CONFIRMED = "RENTAL_CONFIRMED"
    PASS_ISSUED = "PASS_ISSUED"
    PASS_VERIFIED = "PASS_VERIFIED"
    PASS_REVOKED = "PASS_REVOKED"
    PASS_ROTATED = "PASS_ROTATED"
    PICKUP_INITIATED = "PICKUP_INITIATED"
    PICKUP_VERIFIED = "PICKUP_VERIFIED"
    RETURN_INITIATED = "RETURN_INITIATED"
    RETURN_VERIFIED = "RETURN_VERIFIED"
    HANDOVER_CODE_GENERATED = "HANDOVER_CODE_GENERATED"
    HANDOVER_VERIFICATION_FAILED = "HANDOVER_VERIFICATION_FAILED"
    EVIDENCE_CHECKPOINT_SUBMITTED = "EVIDENCE_CHECKPOINT_SUBMITTED"
    EVIDENCE_CHECKPOINT_LOCKED = "EVIDENCE_CHECKPOINT_LOCKED"
    EVIDENCE_MISSING_EXCEPTION = "EVIDENCE_MISSING_EXCEPTION"
    EVIDENCE_PARTNER_INCIDENT_REPORTED = "EVIDENCE_PARTNER_INCIDENT_REPORTED"
    REVIEW_SUBMITTED = "REVIEW_SUBMITTED"
    DISPUTE_OPENED = "DISPUTE_OPENED"
    DISPUTE_UPDATED = "DISPUTE_UPDATED"
    DISPUTE_RESOLVED = "DISPUTE_RESOLVED"
    RENTAL_CANCELLED = "RENTAL_CANCELLED"


class DeliveryLegType(StrEnum):
    """Delivery partner leg direction."""

    PICKUP = "PICKUP"
    RETURN = "RETURN"


class DeliveryLegStatus(StrEnum):
    """Delivery partner job execution state machine."""

    PENDING_ASSIGNMENT = "PENDING_ASSIGNMENT"
    OFFERED = "OFFERED"
    ACCEPTED = "ACCEPTED"
    PARTNER_TO_PICKUP = "PARTNER_TO_PICKUP"
    ITEM_COLLECTED = "ITEM_COLLECTED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    RETURNED_TO_ORIGIN = "RETURNED_TO_ORIGIN"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class DeliveryPricingMode(StrEnum):
    """Configurable delivery pricing calculation strategies."""

    FIXED = "FIXED"
    DISTANCE = "DISTANCE"


class DeliveryEventType(StrEnum):
    """Auditable delivery job lifecycle events."""

    JOB_CREATED = "JOB_CREATED"
    JOB_OFFERED = "JOB_OFFERED"
    JOB_ACCEPTED = "JOB_ACCEPTED"
    JOB_REJECTED = "JOB_REJECTED"
    JOB_OFFER_EXPIRED = "JOB_OFFER_EXPIRED"
    JOB_REASSIGNED = "JOB_REASSIGNED"
    PARTNER_EN_ROUTE_PICKUP = "PARTNER_EN_ROUTE_PICKUP"
    HANDOVER_CODE_GENERATED = "HANDOVER_CODE_GENERATED"
    HANDOVER_VERIFICATION_FAILED = "HANDOVER_VERIFICATION_FAILED"
    COLLECTION_VERIFIED = "COLLECTION_VERIFIED"
    IN_TRANSIT_STARTED = "IN_TRANSIT_STARTED"
    DELIVERY_VERIFIED = "DELIVERY_VERIFIED"
    JOB_FAILED = "JOB_FAILED"
    JOB_CANCELLED = "JOB_CANCELLED"


class DeliveryComplaintStatus(StrEnum):
    """Status of delivery-related complaints reviewed by Admin."""

    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class ConditionStage(StrEnum):
    """Mandatory condition evidence checkpoints."""

    PRE_HANDOVER = "PRE_HANDOVER"
    POST_RETURN = "POST_RETURN"


class EvidenceCheckpointStatus(StrEnum):
    """Status of PRE_HANDOVER / POST_RETURN evidence submission."""

    OPEN = "OPEN"
    SUBMITTED = "SUBMITTED"
    LOCKED = "LOCKED"
    MISSING_EXCEPTION = "MISSING_EXCEPTION"
    CANCELLED = "CANCELLED"


class EvidencePartyRole(StrEnum):
    """Actor role that submitted a condition evidence or incident media item."""

    OWNER = "OWNER"
    RENTER = "RENTER"
    DELIVERY_PARTNER = "DELIVERY_PARTNER"
    ADMIN = "ADMIN"


class EvidenceUploadStatus(StrEnum):
    """Lifecycle state of an uploaded private media object."""

    PENDING_UPLOAD = "PENDING_UPLOAD"
    UPLOADED = "UPLOADED"
    FAILED = "FAILED"
    DELETED = "DELETED"
    EXPIRED = "EXPIRED"


class EvidenceMissingReason(StrEnum):
    """Explicit exception classification when required evidence is missing."""

    OWNER_MISSING = "OWNER_MISSING"
    RENTER_MISSING = "RENTER_MISSING"
    BOTH_MISSING = "BOTH_MISSING"
    PARTY_REFUSED = "PARTY_REFUSED"
    UPLOAD_FAILED = "UPLOAD_FAILED"
    CANCELLED_BEFORE_HANDOVER = "CANCELLED_BEFORE_HANDOVER"


class ReviewModerationStatus(StrEnum):
    """Public visibility / moderation state of a post-rental review."""

    PUBLISHED = "PUBLISHED"
    REPORTED = "REPORTED"
    HIDDEN = "HIDDEN"
    REMOVED = "REMOVED"


class ReviewReportStatus(StrEnum):
    """Moderation ticket status for a reported review."""

    OPEN = "OPEN"
    REVIEWED = "REVIEWED"
    DISMISSED = "DISMISSED"
    ACTION_TAKEN = "ACTION_TAKEN"


class DisputeCategory(StrEnum):
    """Structured dispute categories linked to Rental ID."""

    ITEM_DAMAGED = "ITEM_DAMAGED"
    CONDITION_MISMATCH = "CONDITION_MISMATCH"
    MISSING_ACCESSORIES = "MISSING_ACCESSORIES"
    ITEM_NOT_RETURNED = "ITEM_NOT_RETURNED"
    LATE_RETURN = "LATE_RETURN"
    DELIVERY_DAMAGE = "DELIVERY_DAMAGE"
    DELIVERY_FAILURE = "DELIVERY_FAILURE"
    INCOMPLETE_HANDOVER = "INCOMPLETE_HANDOVER"
    OTHER = "OTHER"


class DisputeStatus(StrEnum):
    """Dispute resolution workflow states."""

    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    WAITING_FOR_INFORMATION = "WAITING_FOR_INFORMATION"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"


class DisputeEventType(StrEnum):
    """Auditable dispute timeline event categories."""

    DISPUTE_CREATED = "DISPUTE_CREATED"
    MESSAGE_ADDED = "MESSAGE_ADDED"
    EVIDENCE_ATTACHED = "EVIDENCE_ATTACHED"
    ADDITIONAL_INFO_REQUESTED = "ADDITIONAL_INFO_REQUESTED"
    STATUS_CHANGED = "STATUS_CHANGED"
    ADMIN_ASSIGNED = "ADMIN_ASSIGNED"
    DISPUTE_RESOLVED = "DISPUTE_RESOLVED"
    DISPUTE_REJECTED = "DISPUTE_REJECTED"
    DISPUTE_CLOSED = "DISPUTE_CLOSED"


class MembershipRoleScope(StrEnum):
    """Role scope for configurable membership plans."""

    OWNER = "OWNER"
    RENTER = "RENTER"


class MembershipPlanTier(StrEnum):
    """Configurable membership plan tiers."""

    FREE = "FREE"
    BASIC = "BASIC"
    PLUS = "PLUS"
    PRO = "PRO"


class SubscriptionStatus(StrEnum):
    """Lifecycle states for user membership subscriptions."""

    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ItemMediaType(StrEnum):
    """Supported media types for rental listings."""

    IMAGE = "IMAGE"
    VIDEO = "VIDEO"


class AvailabilityBlockReason(StrEnum):
    """Reasons an item time window is unavailable for new rentals."""

    OWNER_BLOCK = "OWNER_BLOCK"
    CONFIRMED_RENTAL = "CONFIRMED_RENTAL"


class VerificationScope(StrEnum):
    """Scopes supported by identity and account verification."""

    PHONE = "PHONE"
    EMAIL = "EMAIL"
    IDENTITY = "IDENTITY"
    DELIVERY_PARTNER = "DELIVERY_PARTNER"


class VerificationStatus(StrEnum):
    """Lifecycle states for identity, partner, phone, and email verification."""

    NOT_STARTED = "NOT_STARTED"
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RESUBMISSION_REQUIRED = "RESUBMISSION_REQUIRED"


class AdminPermissionScope(StrEnum):
    """Granular permission tiers for Admin dashboard access."""

    OPERATIONS = "OPERATIONS"
    TRUST_MODERATOR = "TRUST_MODERATOR"
    SECURITY_AUDITOR = "SECURITY_AUDITOR"
    SUPER_ADMIN = "SUPER_ADMIN"


class ReviewSubjectRole(StrEnum):
    """Target role evaluated in a rental or delivery review."""

    OWNER = "OWNER"
    RENTER = "RENTER"
    DELIVERY_PARTNER = "DELIVERY_PARTNER"


class DeliveryConversationStatus(StrEnum):
    """Lifecycle states for delivery-job scoped chat threads."""

    ACTIVE = "ACTIVE"
    READ_ONLY = "READ_ONLY"
    CLOSED = "CLOSED"


class ChatMessageType(StrEnum):
    """Supported message variants inside delivery job chat."""

    TEXT = "TEXT"
    QUICK_REPLY = "QUICK_REPLY"
    SYSTEM = "SYSTEM"


class ChatReportStatus(StrEnum):
    """Moderation status for reported delivery chat messages."""

    OPEN = "OPEN"
    REVIEWED = "REVIEWED"
    ACTION_TAKEN = "ACTION_TAKEN"
    DISMISSED = "DISMISSED"


class NotificationCategory(StrEnum):
    """Unified platform notification categories."""

    RENTAL_REQUEST = "RENTAL_REQUEST"
    NEGOTIATION = "NEGOTIATION"
    RENTAL_CONFIRMED = "RENTAL_CONFIRMED"
    DELIVERY_ASSIGNMENT = "DELIVERY_ASSIGNMENT"
    CHAT_MESSAGE = "CHAT_MESSAGE"
    PICKUP_UPDATE = "PICKUP_UPDATE"
    RETURN_UPDATE = "RETURN_UPDATE"
    HANDOVER_COMPLETE = "HANDOVER_COMPLETE"
    REVIEW_REQUEST = "REVIEW_REQUEST"
    VERIFICATION_STATUS = "VERIFICATION_STATUS"
    DISPUTE_UPDATE = "DISPUTE_UPDATE"


class SecurityEventSeverity(StrEnum):
    """Severity levels for security audit trail entries."""

    INFO = "INFO"
    WARN = "WARN"
    CRITICAL = "CRITICAL"
