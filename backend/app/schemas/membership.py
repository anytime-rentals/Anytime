from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import (
    DeliveryApprovalStatus,
    MembershipPlanTier,
    MembershipRoleScope,
    SubscriptionStatus,
    UserRole,
)
from app.schemas.auth import DeliveryPartnerProfileOut


class MembershipPlanOut(BaseModel):
    """Configurable membership plan stored in PostgreSQL."""

    id: UUID
    code: str
    role_scope: MembershipRoleScope
    tier: MembershipPlanTier
    name: str
    description: str | None = None
    currency: str
    monthly_price_paise: int
    billing_interval_days: int
    entitlements: dict[str, Any]
    is_default: bool
    is_active: bool


class MembershipPlanCreateRequest(BaseModel):
    """Admin creation payload for a configurable membership plan."""

    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    role_scope: MembershipRoleScope
    tier: MembershipPlanTier
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    monthly_price_paise: int = Field(ge=0)
    billing_interval_days: int = Field(default=30, ge=1, le=365)
    entitlements: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False
    is_active: bool = True


class MembershipPlanUpdateRequest(BaseModel):
    """Admin update payload for an existing membership plan."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    monthly_price_paise: int | None = Field(default=None, ge=0)
    billing_interval_days: int | None = Field(default=None, ge=1, le=365)
    entitlements: dict[str, Any] | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class UserMembershipOut(BaseModel):
    """User subscription record bound to a role_scope."""

    id: UUID
    user_id: UUID
    plan_id: UUID
    role_scope: MembershipRoleScope
    status: SubscriptionStatus
    starts_at: datetime
    ends_at: datetime | None = None
    cancelled_at: datetime | None = None
    plan: MembershipPlanOut


class SubscribePlanRequest(BaseModel):
    """Activate or switch to a configurable membership plan."""

    plan_id: UUID


class RoleEntitlementOut(BaseModel):
    """Resolved runtime entitlements for a user's Owner or Renter scope."""

    role_scope: MembershipRoleScope
    plan_code: str | None = None
    tier: MembershipPlanTier | None = None
    status: SubscriptionStatus | None = None
    entitlements: dict[str, Any]


class MyMembershipsOut(BaseModel):
    """Current user's subscriptions and resolved entitlements."""

    subscriptions: list[UserMembershipOut]
    entitlements_by_scope: dict[MembershipRoleScope, RoleEntitlementOut]


class AdminOverviewOut(BaseModel):
    """High-level platform counts for Admin dashboard."""

    total_users: int
    active_sessions: int
    active_memberships: int
    pending_delivery_partners: int
    configured_plans: int


class AdminUserOut(BaseModel):
    """Admin user directory entry."""

    id: UUID
    email: str
    full_name: str
    active_role: UserRole
    roles: list[UserRole]
    is_active: bool
    is_verified: bool
    suspended_at: datetime | None = None
    suspension_reason: str | None = None
    admin_scope: str | None = None
    delivery_approval_status: DeliveryApprovalStatus | None = None
    delivery_partner_profile: DeliveryPartnerProfileOut | None = None
    created_at: datetime


class DeliveryPartnerApprovalRequest(BaseModel):
    """Admin approval/rejection/suspension action for a delivery partner."""

    approval_status: DeliveryApprovalStatus
    rejection_reason: str | None = Field(default=None, max_length=255)
