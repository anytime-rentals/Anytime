"""Central ORM model registry imported by Alembic migrations."""

from app.database.base import Base
from app.models.auth import AuthOtp, AuthSession, PasswordResetToken
from app.models.category import Category
from app.models.delivery import (
    AdminAuditLog,
    DeliveryComplaint,
    DeliveryJob,
    DeliveryJobEvent,
    DeliveryPricingConfig,
)
from app.models.evidence_dispute import (
    DisputeEvent,
    DisputeEvidence,
    DisputeMessage,
    EvidenceRequirementConfig,
    RentalDispute,
    RentalEvidence,
    RentalEvidenceCheckpoint,
    RentalReview,
    ReviewReport,
)
from app.models.handover import HandoverVerification
from app.models.item import Item, ItemAvailabilityBlock, ItemMedia
from app.models.membership import MembershipPlan, UserMembership
from app.models.rental import (
    NegotiationMessage,
    NegotiationOffer,
    Rental,
    RentalEvent,
    RentalNegotiation,
    RentalPass,
)
from app.models.trust_comms import (
    DataExportRequest,
    DeliveryChatMessage,
    DeliveryChatReport,
    DeliveryConversation,
    Notification,
    SecurityEvent,
    UserPreference,
    UserVerification,
)
from app.models.user import (
    DeliveryPartnerProfile,
    User,
    UserProfile,
    UserRoleAssignment,
)

__all__ = [
    "AdminAuditLog",
    "AuthOtp",
    "AuthSession",
    "Base",
    "Category",
    "DataExportRequest",
    "DeliveryChatMessage",
    "DeliveryChatReport",
    "DeliveryComplaint",
    "DeliveryConversation",
    "DeliveryJob",
    "DeliveryJobEvent",
    "DeliveryPartnerProfile",
    "DeliveryPricingConfig",
    "DisputeEvent",
    "DisputeEvidence",
    "DisputeMessage",
    "EvidenceRequirementConfig",
    "HandoverVerification",
    "Item",
    "ItemAvailabilityBlock",
    "ItemMedia",
    "MembershipPlan",
    "NegotiationMessage",
    "NegotiationOffer",
    "Notification",
    "PasswordResetToken",
    "Rental",
    "RentalDispute",
    "RentalEvent",
    "RentalEvidence",
    "RentalEvidenceCheckpoint",
    "RentalNegotiation",
    "RentalPass",
    "RentalReview",
    "ReviewReport",
    "SecurityEvent",
    "User",
    "UserMembership",
    "UserPreference",
    "UserProfile",
    "UserRoleAssignment",
    "UserVerification",
]
