from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import AuthContext, ensure_utc, require_roles
from app.core.enums import DeliveryApprovalStatus, SubscriptionStatus, UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.models import (
    AuthSession,
    DeliveryPartnerProfile,
    MembershipPlan,
    User,
    UserMembership,
)
from app.modules.memberships.service import serialize_plan
from app.schemas import (
    AdminOverviewOut,
    AdminUserOut,
    DeliveryPartnerApprovalRequest,
    DeliveryPartnerProfileOut,
    MembershipPlanCreateRequest,
    MembershipPlanOut,
    MembershipPlanUpdateRequest,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


@router.get("/overview", response_model=AdminOverviewOut)
def get_admin_overview(
    db: Annotated[Session, Depends(get_db)],
) -> AdminOverviewOut:
    """Return high-level platform metrics for authorized admins."""
    now = datetime.now(UTC)
    total_users = db.scalar(select(func.count(User.id))) or 0
    active_sessions = (
        db.scalar(
            select(func.count(AuthSession.id)).where(
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
        )
        or 0
    )
    active_memberships = (
        db.scalar(
            select(func.count(UserMembership.id)).where(
                UserMembership.status == SubscriptionStatus.ACTIVE.value
            )
        )
        or 0
    )
    pending_partners = (
        db.scalar(
            select(func.count(DeliveryPartnerProfile.id)).where(
                DeliveryPartnerProfile.approval_status
                == DeliveryApprovalStatus.PENDING.value
            )
        )
        or 0
    )
    configured_plans = db.scalar(select(func.count(MembershipPlan.id))) or 0

    return AdminOverviewOut(
        total_users=total_users,
        active_sessions=active_sessions,
        active_memberships=active_memberships,
        pending_delivery_partners=pending_partners,
        configured_plans=configured_plans,
    )


@router.get("/users", response_model=list[AdminUserOut])
def list_admin_users(
    db: Annotated[Session, Depends(get_db)],
    _auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
) -> list[AdminUserOut]:
    """List registered accounts, roles, and partner approval statuses."""
    users = list(
        db.scalars(
            select(User)
            .options(
                selectinload(User.profile),
                selectinload(User.role_assignments),
                selectinload(User.delivery_partner_profile),
            )
            .order_by(User.created_at.desc())
        ).all()
    )
    return [
        AdminUserOut(
            id=u.id,
            email=u.email,
            full_name=u.profile.full_name if u.profile else "",
            active_role=UserRole(u.active_role),
            roles=[UserRole(r.role) for r in u.role_assignments if r.is_active],
            is_active=u.is_active,
            is_verified=u.is_verified,
            delivery_approval_status=(
                DeliveryApprovalStatus(u.delivery_partner_profile.approval_status)
                if u.delivery_partner_profile
                else None
            ),
            created_at=ensure_utc(u.created_at),
        )
        for u in users
    ]


@router.get("/membership-plans", response_model=list[MembershipPlanOut])
def list_all_membership_plans(
    db: Annotated[Session, Depends(get_db)],
) -> list[MembershipPlanOut]:
    """List all membership plans (active and inactive) for admin configuration."""
    plans = list(
        db.scalars(
            select(MembershipPlan).order_by(
                MembershipPlan.role_scope.asc(),
                MembershipPlan.monthly_price_paise.asc(),
            )
        ).all()
    )
    return [serialize_plan(p) for p in plans]


@router.post(
    "/membership-plans",
    response_model=MembershipPlanOut,
    status_code=status.HTTP_201_CREATED,
)
def create_membership_plan(
    payload: MembershipPlanCreateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MembershipPlanOut:
    """Create a new database-configured membership plan."""
    if db.scalar(select(MembershipPlan).where(MembershipPlan.code == payload.code)) is not None:
        raise AnytimeError(
            code="PLAN_CODE_EXISTS",
            message="A membership plan with this code already exists.",
            status_code=409,
        )
    plan = MembershipPlan(
        code=payload.code,
        role_scope=payload.role_scope.value,
        tier=payload.tier.value,
        name=payload.name,
        description=payload.description,
        currency=payload.currency,
        monthly_price_paise=payload.monthly_price_paise,
        billing_interval_days=payload.billing_interval_days,
        entitlements_json=payload.entitlements,
        is_default=payload.is_default,
        is_active=payload.is_active,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return serialize_plan(plan)


@router.patch("/membership-plans/{plan_id}", response_model=MembershipPlanOut)
def update_membership_plan(
    plan_id: UUID,
    payload: MembershipPlanUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MembershipPlanOut:
    """Update pricing, entitlements, or active status for a membership plan."""
    plan = db.scalar(select(MembershipPlan).where(MembershipPlan.id == plan_id))
    if plan is None:
        raise AnytimeError(
            code="PLAN_NOT_FOUND",
            message="Membership plan was not found.",
            status_code=404,
        )

    for field in (
        "name",
        "description",
        "monthly_price_paise",
        "billing_interval_days",
        "is_default",
        "is_active",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(plan, field, value)

    if payload.entitlements is not None:
        plan.entitlements_json = payload.entitlements

    db.commit()
    db.refresh(plan)
    return serialize_plan(plan)


@router.patch(
    "/delivery-partners/{user_id}/status",
    response_model=DeliveryPartnerProfileOut,
)
def update_delivery_partner_status(
    user_id: UUID,
    payload: DeliveryPartnerApprovalRequest,
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPartnerProfileOut:
    """Approve or suspend a delivery partner applicant."""
    partner_profile = db.scalar(
        select(DeliveryPartnerProfile).where(DeliveryPartnerProfile.user_id == user_id)
    )
    if partner_profile is None:
        raise AnytimeError(
            code="PARTNER_PROFILE_NOT_FOUND",
            message="Delivery partner profile was not found.",
            status_code=404,
        )

    partner_profile.approval_status = payload.approval_status.value
    db.commit()
    db.refresh(partner_profile)
    return DeliveryPartnerProfileOut(
        vehicle_type=partner_profile.vehicle_type,
        service_area=partner_profile.service_area,
        license_number=partner_profile.license_number,
        approval_status=DeliveryApprovalStatus(partner_profile.approval_status),
    )
