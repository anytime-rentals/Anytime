from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import AuthContext, ensure_utc, require_roles
from app.core.enums import (
    DeliveryApprovalStatus,
    DeliveryComplaintStatus,
    DeliveryLegStatus,
    DeliveryLegType,
    SubscriptionStatus,
    UserRole,
)
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.models import (
    AdminAuditLog,
    AuthSession,
    DeliveryComplaint,
    DeliveryJob,
    DeliveryPartnerProfile,
    DeliveryPricingConfig,
    MembershipPlan,
    User,
    UserMembership,
)
from app.modules.delivery.job_service import (
    admin_assign_or_offer_job,
    admin_release_job_to_pool,
    expire_stale_offers,
    serialize_job,
)
from app.modules.delivery.pricing_service import serialize_pricing_config
from app.modules.memberships.service import serialize_plan
from app.schemas import (
    AdminAuditLogOut,
    AdminDeliveryMetricsOut,
    AdminOverviewOut,
    AdminUserOut,
    DeliveryComplaintOut,
    DeliveryComplaintUpdateRequest,
    DeliveryJobAssignRequest,
    DeliveryJobOut,
    DeliveryPartnerApprovalRequest,
    DeliveryPartnerProfileOut,
    DeliveryPricingConfigOut,
    DeliveryPricingCreateRequest,
    DeliveryPricingUpdateRequest,
    MembershipPlanCreateRequest,
    MembershipPlanOut,
    MembershipPlanUpdateRequest,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


def _record_admin_audit(
    db: Session,
    *,
    admin_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID | str,
    metadata: dict[str, Any] | None = None,
) -> None:
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            metadata_json=metadata or {},
        )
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
            delivery_partner_profile=(
                DeliveryPartnerProfileOut(
                    vehicle_type=u.delivery_partner_profile.vehicle_type,
                    vehicle_details=u.delivery_partner_profile.vehicle_details,
                    service_area=u.delivery_partner_profile.service_area,
                    license_number=u.delivery_partner_profile.license_number,
                    verification_doc_ref=u.delivery_partner_profile.verification_doc_ref,
                    contact_phone=u.delivery_partner_profile.contact_phone,
                    is_available=u.delivery_partner_profile.is_available,
                    approval_status=DeliveryApprovalStatus(
                        u.delivery_partner_profile.approval_status
                    ),
                    rejection_reason=u.delivery_partner_profile.rejection_reason,
                )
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
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPartnerProfileOut:
    """Approve, reject, suspend, or reactivate a delivery partner applicant."""
    partner_profile = db.scalar(
        select(DeliveryPartnerProfile).where(DeliveryPartnerProfile.user_id == user_id)
    )
    if partner_profile is None:
        raise AnytimeError(
            code="PARTNER_PROFILE_NOT_FOUND",
            message="Delivery partner profile was not found.",
            status_code=404,
        )

    prev_status = partner_profile.approval_status
    partner_profile.approval_status = payload.approval_status.value
    if payload.approval_status == DeliveryApprovalStatus.APPROVED:
        partner_profile.approved_at = datetime.now(UTC)
        partner_profile.approved_by_admin_id = auth_ctx.user.id
        partner_profile.rejection_reason = None
    elif payload.rejection_reason is not None:
        partner_profile.rejection_reason = payload.rejection_reason

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="PARTNER_STATUS_UPDATED",
        entity_type="delivery_partner_profile",
        entity_id=partner_profile.user_id,
        metadata={
            "from_status": prev_status,
            "to_status": payload.approval_status.value,
            "rejection_reason": payload.rejection_reason,
        },
    )
    db.commit()
    db.refresh(partner_profile)
    return DeliveryPartnerProfileOut(
        vehicle_type=partner_profile.vehicle_type,
        vehicle_details=partner_profile.vehicle_details,
        service_area=partner_profile.service_area,
        license_number=partner_profile.license_number,
        verification_doc_ref=partner_profile.verification_doc_ref,
        contact_phone=partner_profile.contact_phone,
        is_available=partner_profile.is_available,
        approval_status=DeliveryApprovalStatus(partner_profile.approval_status),
        rejection_reason=partner_profile.rejection_reason,
    )


@router.get("/delivery/metrics", response_model=AdminDeliveryMetricsOut)
def get_admin_delivery_metrics(
    db: Annotated[Session, Depends(get_db)],
) -> AdminDeliveryMetricsOut:
    """Return delivery partner, job, complaint, and recorded fee metrics."""
    partner_rows = list(db.scalars(select(DeliveryPartnerProfile)).all())
    jobs = list(db.scalars(select(DeliveryJob)).all())
    open_complaints = (
        db.scalar(
            select(func.count(DeliveryComplaint.id)).where(
                DeliveryComplaint.status.in_(
                    [
                        DeliveryComplaintStatus.OPEN.value,
                        DeliveryComplaintStatus.UNDER_REVIEW.value,
                    ]
                )
            )
        )
        or 0
    )
    completed_jobs = [
        j
        for j in jobs
        if j.status
        in (
            DeliveryLegStatus.DELIVERED.value,
            DeliveryLegStatus.RETURNED_TO_ORIGIN.value,
        )
    ]

    return AdminDeliveryMetricsOut(
        pending_partners=sum(
            1
            for p in partner_rows
            if p.approval_status == DeliveryApprovalStatus.PENDING.value
        ),
        approved_partners=sum(
            1
            for p in partner_rows
            if p.approval_status == DeliveryApprovalStatus.APPROVED.value
        ),
        rejected_partners=sum(
            1
            for p in partner_rows
            if p.approval_status == DeliveryApprovalStatus.REJECTED.value
        ),
        suspended_partners=sum(
            1
            for p in partner_rows
            if p.approval_status == DeliveryApprovalStatus.SUSPENDED.value
        ),
        total_jobs=len(jobs),
        pending_assignment_jobs=sum(
            1
            for j in jobs
            if j.status
            in (
                DeliveryLegStatus.PENDING_ASSIGNMENT.value,
                DeliveryLegStatus.OFFERED.value,
            )
        ),
        active_jobs=sum(
            1
            for j in jobs
            if j.status
            in (
                DeliveryLegStatus.ACCEPTED.value,
                DeliveryLegStatus.PARTNER_TO_PICKUP.value,
                DeliveryLegStatus.ITEM_COLLECTED.value,
                DeliveryLegStatus.IN_TRANSIT.value,
            )
        ),
        completed_jobs=len(completed_jobs),
        failed_jobs=sum(
            1 for j in jobs if j.status == DeliveryLegStatus.FAILED.value
        ),
        open_complaints=open_complaints,
        recorded_completed_fees_paise=sum(
            j.delivery_fee_paise for j in completed_jobs
        ),
    )


@router.get("/delivery/jobs", response_model=list[DeliveryJobOut])
def list_admin_delivery_jobs(
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[DeliveryLegStatus | None, Query(alias="status")] = None,
    leg_type: Annotated[DeliveryLegType | None, Query()] = None,
) -> list[DeliveryJobOut]:
    """Monitor all delivery jobs, assignments, failed/delayed legs, and events."""
    stmt = (
        select(DeliveryJob)
        .execution_options(populate_existing=True)
        .options(
            selectinload(DeliveryJob.assigned_partner).selectinload(User.profile),
            selectinload(DeliveryJob.assigned_partner).selectinload(
                User.delivery_partner_profile
            ),
            selectinload(DeliveryJob.events),
        )
        .order_by(DeliveryJob.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(DeliveryJob.status == status_filter.value)
    if leg_type is not None:
        stmt = stmt.where(DeliveryJob.leg_type == leg_type.value)

    jobs = list(db.scalars(stmt).all())
    if expire_stale_offers(db, jobs):
        db.commit()
    return [serialize_job(j, viewer_role="ADMIN") for j in jobs]


@router.post("/delivery/jobs/{job_id}/assign", response_model=DeliveryJobOut)
def post_admin_assign_job(
    job_id: UUID,
    payload: DeliveryJobAssignRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Admin offers/assigns a delivery job to an eligible partner."""
    job_out = admin_assign_or_offer_job(
        db,
        admin_id=auth_ctx.user.id,
        job_id=job_id,
        partner_user_id=payload.partner_user_id,
        offer_expiry_minutes=payload.offer_expiry_minutes,
    )
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="DELIVERY_JOB_ASSIGNED",
        entity_type="delivery_job",
        entity_id=job_id,
        metadata={
            "partner_user_id": str(payload.partner_user_id),
            "offer_expiry_minutes": payload.offer_expiry_minutes,
        },
    )
    db.commit()
    return job_out


@router.post("/delivery/jobs/{job_id}/reassign", response_model=DeliveryJobOut)
def post_admin_release_job(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Admin releases a failed/stalled/offered job back to PENDING_ASSIGNMENT."""
    job_out = admin_release_job_to_pool(
        db,
        admin_id=auth_ctx.user.id,
        job_id=job_id,
    )
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="DELIVERY_JOB_RELEASED",
        entity_type="delivery_job",
        entity_id=job_id,
    )
    db.commit()
    return job_out


@router.get("/delivery/pricing", response_model=list[DeliveryPricingConfigOut])
def list_admin_delivery_pricing(
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryPricingConfigOut]:
    """List all configured delivery pricing rules."""
    configs = list(
        db.scalars(
            select(DeliveryPricingConfig).order_by(
                DeliveryPricingConfig.is_default.desc(),
                DeliveryPricingConfig.code.asc(),
            )
        ).all()
    )
    return [serialize_pricing_config(c) for c in configs]


@router.post(
    "/delivery/pricing",
    response_model=DeliveryPricingConfigOut,
    status_code=status.HTTP_201_CREATED,
)
def create_admin_delivery_pricing(
    payload: DeliveryPricingCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPricingConfigOut:
    """Create a configurable delivery pricing rule."""
    if (
        db.scalar(
            select(DeliveryPricingConfig).where(
                DeliveryPricingConfig.code == payload.code
            )
        )
        is not None
    ):
        raise AnytimeError(
            code="PRICING_CODE_EXISTS",
            message="A delivery pricing rule with this code already exists.",
            status_code=409,
        )

    cfg = DeliveryPricingConfig(
        code=payload.code,
        name=payload.name,
        city=payload.city,
        currency=payload.currency.upper(),
        pricing_mode=payload.pricing_mode.value,
        base_pickup_fee_paise=payload.base_pickup_fee_paise,
        base_return_fee_paise=payload.base_return_fee_paise,
        per_km_rate_paise=payload.per_km_rate_paise,
        min_fee_paise=payload.min_fee_paise,
        is_default=payload.is_default,
        is_active=payload.is_active,
    )
    db.add(cfg)
    db.flush()
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="DELIVERY_PRICING_CREATED",
        entity_type="delivery_pricing_config",
        entity_id=cfg.id,
        metadata={"code": cfg.code, "pricing_mode": cfg.pricing_mode},
    )
    db.commit()
    db.refresh(cfg)
    return serialize_pricing_config(cfg)


@router.patch(
    "/delivery/pricing/{config_id}",
    response_model=DeliveryPricingConfigOut,
)
def update_admin_delivery_pricing(
    config_id: UUID,
    payload: DeliveryPricingUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPricingConfigOut:
    """Update configurable delivery pricing rule."""
    cfg = db.scalar(
        select(DeliveryPricingConfig).where(DeliveryPricingConfig.id == config_id)
    )
    if cfg is None:
        raise AnytimeError(
            code="PRICING_NOT_FOUND",
            message="Delivery pricing rule was not found.",
            status_code=404,
        )

    for field in (
        "name",
        "city",
        "base_pickup_fee_paise",
        "base_return_fee_paise",
        "per_km_rate_paise",
        "min_fee_paise",
        "is_default",
        "is_active",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(cfg, field, value)
    if payload.pricing_mode is not None:
        cfg.pricing_mode = payload.pricing_mode.value

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="DELIVERY_PRICING_UPDATED",
        entity_type="delivery_pricing_config",
        entity_id=cfg.id,
        metadata={"code": cfg.code},
    )
    db.commit()
    db.refresh(cfg)
    return serialize_pricing_config(cfg)


@router.get("/delivery/complaints", response_model=list[DeliveryComplaintOut])
def list_admin_delivery_complaints(
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryComplaintOut]:
    """Review delivery complaints filed by owners or renters."""
    complaints = list(
        db.scalars(
            select(DeliveryComplaint).order_by(DeliveryComplaint.created_at.desc())
        ).all()
    )
    return [
        DeliveryComplaintOut(
            id=c.id,
            job_id=c.job_id,
            rental_id=c.rental_id,
            reported_by_user_id=c.reported_by_user_id,
            reason_code=c.reason_code,
            description=c.description,
            status=DeliveryComplaintStatus(c.status),
            resolution_notes=c.resolution_notes,
            resolved_by_admin_id=c.resolved_by_admin_id,
            created_at=ensure_utc(c.created_at),
        )
        for c in complaints
    ]


@router.patch(
    "/delivery/complaints/{complaint_id}",
    response_model=DeliveryComplaintOut,
)
def update_admin_delivery_complaint(
    complaint_id: UUID,
    payload: DeliveryComplaintUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryComplaintOut:
    """Update complaint status and resolution notes."""
    complaint = db.scalar(
        select(DeliveryComplaint).where(DeliveryComplaint.id == complaint_id)
    )
    if complaint is None:
        raise AnytimeError(
            code="COMPLAINT_NOT_FOUND",
            message="Delivery complaint was not found.",
            status_code=404,
        )

    complaint.status = payload.status.value
    if payload.resolution_notes is not None:
        complaint.resolution_notes = payload.resolution_notes
    if payload.status in (
        DeliveryComplaintStatus.RESOLVED,
        DeliveryComplaintStatus.DISMISSED,
    ):
        complaint.resolved_by_admin_id = auth_ctx.user.id

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="DELIVERY_COMPLAINT_UPDATED",
        entity_type="delivery_complaint",
        entity_id=complaint.id,
        metadata={"status": complaint.status},
    )
    db.commit()
    db.refresh(complaint)
    return DeliveryComplaintOut(
        id=complaint.id,
        job_id=complaint.job_id,
        rental_id=complaint.rental_id,
        reported_by_user_id=complaint.reported_by_user_id,
        reason_code=complaint.reason_code,
        description=complaint.description,
        status=DeliveryComplaintStatus(complaint.status),
        resolution_notes=complaint.resolution_notes,
        resolved_by_admin_id=complaint.resolved_by_admin_id,
        created_at=ensure_utc(complaint.created_at),
    )


@router.get("/audit-logs", response_model=list[AdminAuditLogOut])
def list_admin_audit_logs(
    db: Annotated[Session, Depends(get_db)],
) -> list[AdminAuditLogOut]:
    """List recent administrative audit trail records."""
    logs = list(
        db.scalars(
            select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(100)
        ).all()
    )
    return [
        AdminAuditLogOut(
            id=log.id,
            actor_admin_id=log.actor_admin_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            metadata=dict(log.metadata_json or {}),
            created_at=ensure_utc(log.created_at),
        )
        for log in logs
    ]
