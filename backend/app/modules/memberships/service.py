from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import ensure_utc
from app.core.enums import (
    MembershipPlanTier,
    MembershipRoleScope,
    SubscriptionStatus,
    UserRole,
)
from app.core.exceptions import AnytimeError
from app.models import MembershipPlan, UserMembership
from app.schemas import (
    MembershipPlanOut,
    MyMembershipsOut,
    RoleEntitlementOut,
    UserMembershipOut,
)


def serialize_plan(plan: MembershipPlan) -> MembershipPlanOut:
    """Convert ORM MembershipPlan to response schema."""
    return MembershipPlanOut(
        id=plan.id,
        code=plan.code,
        role_scope=MembershipRoleScope(plan.role_scope),
        tier=MembershipPlanTier(plan.tier),
        name=plan.name,
        description=plan.description,
        currency=plan.currency,
        monthly_price_paise=plan.monthly_price_paise,
        billing_interval_days=plan.billing_interval_days,
        entitlements=dict(plan.entitlements_json or {}),
        is_default=plan.is_default,
        is_active=plan.is_active,
    )


def serialize_user_membership(membership: UserMembership) -> UserMembershipOut:
    """Convert ORM UserMembership to response schema."""
    return UserMembershipOut(
        id=membership.id,
        user_id=membership.user_id,
        plan_id=membership.plan_id,
        role_scope=MembershipRoleScope(membership.role_scope),
        status=SubscriptionStatus(membership.status),
        starts_at=ensure_utc(membership.starts_at),
        ends_at=ensure_utc(membership.ends_at) if membership.ends_at else None,
        cancelled_at=ensure_utc(membership.cancelled_at) if membership.cancelled_at else None,
        plan=serialize_plan(membership.plan),
    )


def list_active_plans(
    db: Session,
    role_scope: MembershipRoleScope | None = None,
) -> list[MembershipPlanOut]:
    """Return active configurable plans from database."""
    stmt = select(MembershipPlan).where(MembershipPlan.is_active.is_(True))
    if role_scope is not None:
        stmt = stmt.where(MembershipPlan.role_scope == role_scope.value)
    stmt = stmt.order_by(MembershipPlan.role_scope.asc(), MembershipPlan.monthly_price_paise.asc())
    plans = list(db.scalars(stmt).all())
    return [serialize_plan(p) for p in plans]


def expire_elapsed_memberships(db: Session, user_id: UUID) -> None:
    """Transition active memberships whose ends_at has elapsed to EXPIRED."""
    now = datetime.now(UTC)
    active_rows = list(
        db.scalars(
            select(UserMembership).where(
                UserMembership.user_id == user_id,
                UserMembership.status == SubscriptionStatus.ACTIVE.value,
                UserMembership.ends_at.is_not(None),
            )
        ).all()
    )
    changed = False
    for row in active_rows:
        if row.ends_at is not None and ensure_utc(row.ends_at) <= now:
            row.status = SubscriptionStatus.EXPIRED.value
            changed = True
    if changed:
        db.flush()


def assign_default_memberships(db: Session, user_id: UUID, roles: list[UserRole]) -> None:
    """Assign database-configured default plans for each applicable role scope."""
    applicable_scopes = [
        scope
        for scope in (MembershipRoleScope.OWNER, MembershipRoleScope.RENTER)
        if UserRole(scope.value) in roles
    ]
    if not applicable_scopes:
        return

    now = datetime.now(UTC)
    default_plans = list(
        db.scalars(
            select(MembershipPlan).where(
                MembershipPlan.is_default.is_(True),
                MembershipPlan.is_active.is_(True),
                MembershipPlan.role_scope.in_([s.value for s in applicable_scopes]),
            )
        ).all()
    )
    for plan in default_plans:
        existing = db.scalar(
            select(UserMembership).where(
                UserMembership.user_id == user_id,
                UserMembership.role_scope == plan.role_scope,
                UserMembership.status == SubscriptionStatus.ACTIVE.value,
            )
        )
        if existing is None:
            db.add(
                UserMembership(
                    user_id=user_id,
                    plan_id=plan.id,
                    role_scope=plan.role_scope,
                    status=SubscriptionStatus.ACTIVE.value,
                    starts_at=now,
                    ends_at=None,
                )
            )
    db.flush()


def get_user_memberships_and_entitlements(
    db: Session,
    user_id: UUID,
) -> MyMembershipsOut:
    """Return user's memberships and resolved runtime entitlements per scope."""
    expire_elapsed_memberships(db, user_id)

    subscriptions = list(
        db.scalars(
            select(UserMembership)
            .options(selectinload(UserMembership.plan))
            .where(UserMembership.user_id == user_id)
            .order_by(UserMembership.created_at.desc())
        ).all()
    )

    entitlements_by_scope: dict[MembershipRoleScope, RoleEntitlementOut] = {}
    for scope in (MembershipRoleScope.OWNER, MembershipRoleScope.RENTER):
        active_for_scope = next(
            (
                sub
                for sub in subscriptions
                if sub.role_scope == scope.value
                and sub.status == SubscriptionStatus.ACTIVE.value
            ),
            None,
        )
        if active_for_scope is not None:
            entitlements_by_scope[scope] = RoleEntitlementOut(
                role_scope=scope,
                plan_code=active_for_scope.plan.code,
                tier=MembershipPlanTier(active_for_scope.plan.tier),
                status=SubscriptionStatus(active_for_scope.status),
                entitlements=dict(active_for_scope.plan.entitlements_json or {}),
            )
        else:
            default_plan = db.scalar(
                select(MembershipPlan).where(
                    MembershipPlan.role_scope == scope.value,
                    MembershipPlan.is_default.is_(True),
                    MembershipPlan.is_active.is_(True),
                )
            )
            entitlements_by_scope[scope] = RoleEntitlementOut(
                role_scope=scope,
                plan_code=default_plan.code if default_plan else None,
                tier=MembershipPlanTier(default_plan.tier) if default_plan else None,
                status=SubscriptionStatus.EXPIRED
                if any(s.role_scope == scope.value for s in subscriptions)
                else None,
                entitlements=dict(default_plan.entitlements_json or {}) if default_plan else {},
            )

    db.commit()
    return MyMembershipsOut(
        subscriptions=[serialize_user_membership(sub) for sub in subscriptions],
        entitlements_by_scope=entitlements_by_scope,
    )


def subscribe_user_to_plan(
    db: Session,
    *,
    user_id: UUID,
    user_roles: list[UserRole],
    plan_id: UUID,
) -> UserMembershipOut:
    """Activate a database-configured plan for the user's matching role_scope."""
    plan = db.scalar(select(MembershipPlan).where(MembershipPlan.id == plan_id))
    if plan is None or not plan.is_active:
        raise AnytimeError(
            code="PLAN_NOT_FOUND",
            message="Membership plan was not found or is inactive.",
            status_code=404,
        )

    required_role = UserRole(plan.role_scope)
    if required_role not in user_roles:
        raise AnytimeError(
            code="FORBIDDEN",
            message=f"Account does not hold the {required_role.value} role for this plan.",
            status_code=403,
        )

    expire_elapsed_memberships(db, user_id)
    now = datetime.now(UTC)

    prior_active = list(
        db.scalars(
            select(UserMembership).where(
                UserMembership.user_id == user_id,
                UserMembership.role_scope == plan.role_scope,
                UserMembership.status == SubscriptionStatus.ACTIVE.value,
            )
        ).all()
    )
    for old_sub in prior_active:
        old_sub.status = SubscriptionStatus.CANCELLED.value
        old_sub.cancelled_at = now

    ends_at = (
        None
        if plan.monthly_price_paise == 0 and plan.is_default
        else now + timedelta(days=plan.billing_interval_days)
    )
    new_sub = UserMembership(
        user_id=user_id,
        plan_id=plan.id,
        role_scope=plan.role_scope,
        status=SubscriptionStatus.ACTIVE.value,
        starts_at=now,
        ends_at=ends_at,
    )
    db.add(new_sub)
    db.commit()
    db.refresh(new_sub)
    new_sub.plan = plan
    return serialize_user_membership(new_sub)


def cancel_user_membership(
    db: Session,
    *,
    user_id: UUID,
    membership_id: UUID,
) -> UserMembershipOut:
    """Cancel an active membership owned by the user."""
    membership = db.scalar(
        select(UserMembership)
        .options(selectinload(UserMembership.plan))
        .where(
            UserMembership.id == membership_id,
            UserMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise AnytimeError(
            code="MEMBERSHIP_NOT_FOUND",
            message="Membership subscription was not found.",
            status_code=404,
        )
    if membership.status != SubscriptionStatus.ACTIVE.value:
        raise AnytimeError(
            code="INVALID_STATE",
            message="Only active subscriptions can be cancelled.",
            status_code=400,
        )
    membership.status = SubscriptionStatus.CANCELLED.value
    membership.cancelled_at = datetime.now(UTC)
    db.commit()
    db.refresh(membership)
    return serialize_user_membership(membership)
