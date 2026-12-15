"""Central ORM model registry imported by Alembic migrations."""

from app.database.base import Base
from app.models.auth import AuthOtp, AuthSession, PasswordResetToken
from app.models.delivery import (
    AdminAuditLog,
    DeliveryComplaint,
    DeliveryJob,
    DeliveryJobEvent,
    DeliveryPricingConfig,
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
    "DeliveryComplaint",
    "DeliveryJob",
    "DeliveryJobEvent",
    "DeliveryPartnerProfile",
    "DeliveryPricingConfig",
    "HandoverVerification",
    "Item",
    "ItemAvailabilityBlock",
    "ItemMedia",
    "MembershipPlan",
    "NegotiationMessage",
    "NegotiationOffer",
    "PasswordResetToken",
    "Rental",
    "RentalEvent",
    "RentalNegotiation",
    "RentalPass",
    "User",
    "UserMembership",
    "UserProfile",
    "UserRoleAssignment",
]
