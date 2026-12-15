"""Central ORM model registry imported by Alembic migrations."""

from app.database.base import Base
from app.models.auth import AuthSession, PasswordResetToken
from app.models.item import Item, ItemAvailabilityBlock, ItemMedia
from app.models.membership import MembershipPlan, UserMembership
from app.models.rental import (
    NegotiationMessage,
    NegotiationOffer,
    Rental,
    RentalEvent,
    RentalNegotiation,
    RentalOtp,
    RentalPass,
)
from app.models.user import (
    DeliveryPartnerProfile,
    User,
    UserProfile,
    UserRoleAssignment,
)

__all__ = [
    "AuthSession",
    "Base",
    "DeliveryPartnerProfile",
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
    "RentalOtp",
    "RentalPass",
    "User",
    "UserMembership",
    "UserProfile",
    "UserRoleAssignment",
]
