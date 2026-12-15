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


class RentalOtpPurpose(StrEnum):
    """Separate OTP workflows for pickup handover and item return."""

    PICKUP = "PICKUP"
    RETURN = "RETURN"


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
    RENTAL_CANCELLED = "RENTAL_CANCELLED"


class DeliveryLegType(StrEnum):
    """Delivery partner leg direction."""

    PICKUP = "PICKUP"
    RETURN = "RETURN"


class DeliveryLegStatus(StrEnum):
    """Delivery partner leg execution state."""

    REQUESTED = "REQUESTED"
    ASSIGNED = "ASSIGNED"
    EN_ROUTE = "EN_ROUTE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ConditionStage(StrEnum):
    """Mandatory condition evidence checkpoints."""

    PRE_HANDOVER = "PRE_HANDOVER"
    POST_RETURN = "POST_RETURN"


class DisputeStatus(StrEnum):
    """Dispute resolution workflow states."""

    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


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
