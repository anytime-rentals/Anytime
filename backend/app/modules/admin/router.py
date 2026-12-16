from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.core.deps import AuthContext, ensure_utc, require_admin_scopes, require_roles
from app.core.enums import (
    AdminPermissionScope,
    ChatReportStatus,
    DeliveryApprovalStatus,
    DeliveryComplaintStatus,
    DeliveryLegStatus,
    DeliveryLegType,
    DisputeCategory,
    DisputeStatus,
    SecurityEventSeverity,
    SubscriptionStatus,
    UserRole,
    VerificationScope,
    VerificationStatus,
)
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.models import (
    AdminAuditLog,
    AuthSession,
    DeliveryChatMessage,
    DeliveryComplaint,
    DeliveryConversation,
    DeliveryJob,
    DeliveryPartnerProfile,
    DeliveryPricingConfig,
    Item,
    MembershipPlan,
    Notification,
    Rental,
    RentalReview,
    SecurityEvent,
    User,
    UserMembership,
    UserRoleAssignment,
    UserVerification,
)
from app.modules.auth.security_service import mask_ip_address, record_security_event
from app.modules.categories.service import (
    admin_create_category,
    admin_list_categories,
    admin_update_category,
)
from app.modules.chat.service import (
    admin_get_chat_transcript,
    admin_list_chat_reports,
    admin_moderate_chat_report,
)
from app.modules.delivery.job_service import (
    admin_assign_or_offer_job,
    admin_release_job_to_pool,
    expire_stale_offers,
    serialize_job,
)
from app.modules.delivery.pricing_service import serialize_pricing_config
from app.modules.evidence_disputes import get_storage_dep
from app.modules.evidence_disputes.dispute_service import (
    add_dispute_message,
    admin_update_dispute,
    get_dispute_detail,
    list_disputes_for_admin,
)
from app.modules.evidence_disputes.evidence_service import (
    cleanup_expired_evidence_uploads,
    resolve_evidence_config,
)
from app.modules.evidence_disputes.review_service import (
    admin_moderate_review,
    list_review_reports_for_admin,
    serialize_review,
)
from app.modules.listings.service import serialize_item
from app.modules.memberships.service import serialize_plan
from app.modules.rentals.rental_service import serialize_rental
from app.modules.verifications.service import (
    admin_decide_verification,
    admin_get_verification_document_url,
    admin_list_verifications,
)
from app.schemas import (
    AdminAuditLogOut,
    AdminChatModerationRequest,
    AdminChatTranscriptRequest,
    AdminDeliveryMetricsOut,
    AdminDisputeOut,
    AdminDisputeUpdateRequest,
    AdminOverviewOut,
    AdminRetentionRunOut,
    AdminReviewModerationRequest,
    AdminScopeUpdateRequest,
    AdminUserOut,
    AdminUserSuspensionRequest,
    AdminVerificationAccessRequest,
    AdminVerificationDecisionRequest,
    AdminVerificationDocumentUrlOut,
    CategoryCreateRequest,
    CategoryOut,
    CategoryUpdateRequest,
    ChatMessageOut,
    ChatReportOut,
    DeliveryComplaintOut,
    DeliveryComplaintUpdateRequest,
    DeliveryJobAssignRequest,
    DeliveryJobOut,
    DeliveryPartnerApprovalRequest,
    DeliveryPartnerProfileOut,
    DeliveryPricingConfigOut,
    DeliveryPricingCreateRequest,
    DeliveryPricingUpdateRequest,
    DisputeMessageCreateRequest,
    EvidenceCleanupOut,
    EvidenceRequirementConfigOut,
    EvidenceRequirementConfigUpdateRequest,
    ItemOut,
    MembershipPlanCreateRequest,
    MembershipPlanOut,
    MembershipPlanUpdateRequest,
    RentalOut,
    RentalReviewOut,
    ReviewReportOut,
    SecurityEventOut,
    UserVerificationOut,
)
from app.services.observability import observability, redact_sensitive_dict
from app.services.redis_service import cache_delete
from app.services.storage import StorageProviderProtocol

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
                DeliveryPartnerProfile.approval_status == DeliveryApprovalStatus.PENDING.value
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
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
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
            suspended_at=ensure_utc(u.suspended_at) if u.suspended_at else None,
            suspension_reason=u.suspension_reason,
            admin_scope=next(
                (
                    r.admin_scope or AdminPermissionScope.SUPER_ADMIN.value
                    for r in u.role_assignments
                    if r.is_active and r.role == UserRole.ADMIN.value
                ),
                None,
            ),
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
            1 for p in partner_rows if p.approval_status == DeliveryApprovalStatus.PENDING.value
        ),
        approved_partners=sum(
            1 for p in partner_rows if p.approval_status == DeliveryApprovalStatus.APPROVED.value
        ),
        rejected_partners=sum(
            1 for p in partner_rows if p.approval_status == DeliveryApprovalStatus.REJECTED.value
        ),
        suspended_partners=sum(
            1 for p in partner_rows if p.approval_status == DeliveryApprovalStatus.SUSPENDED.value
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
        failed_jobs=sum(1 for j in jobs if j.status == DeliveryLegStatus.FAILED.value),
        open_complaints=open_complaints,
        recorded_completed_fees_paise=sum(j.delivery_fee_paise for j in completed_jobs),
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
            selectinload(DeliveryJob.assigned_partner).selectinload(User.delivery_partner_profile),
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
        db.scalar(select(DeliveryPricingConfig).where(DeliveryPricingConfig.code == payload.code))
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
    cfg = db.scalar(select(DeliveryPricingConfig).where(DeliveryPricingConfig.id == config_id))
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
        db.scalars(select(DeliveryComplaint).order_by(DeliveryComplaint.created_at.desc())).all()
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
    complaint = db.scalar(select(DeliveryComplaint).where(DeliveryComplaint.id == complaint_id))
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
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[AdminAuditLogOut]:
    """List recent administrative audit trail records."""
    logs = list(
        db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(100)).all()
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


# ---------------------------------------------------------------------------
# M5: Admin Evidence Policy, Cleanup, Review Moderation & Dispute Governance
# ---------------------------------------------------------------------------


@router.get("/evidence/policy", response_model=EvidenceRequirementConfigOut)
def get_admin_evidence_policy(
    db: Annotated[Session, Depends(get_db)],
) -> EvidenceRequirementConfigOut:
    """View active configurable condition evidence requirements."""
    cfg = resolve_evidence_config(db)
    return EvidenceRequirementConfigOut(
        id=cfg.id,
        code=cfg.code,
        name=cfg.name,
        min_photo_count=cfg.min_photo_count,
        max_photo_count=cfg.max_photo_count,
        max_video_count=cfg.max_video_count,
        max_file_size_bytes=cfg.max_file_size_bytes,
        allowed_mime_types=list(cfg.allowed_mime_types_json or []),
        upload_expiry_seconds=cfg.upload_expiry_seconds,
        is_default=cfg.is_default,
        is_active=cfg.is_active,
    )


@router.patch("/evidence/policy", response_model=EvidenceRequirementConfigOut)
def update_admin_evidence_policy(
    payload: EvidenceRequirementConfigUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> EvidenceRequirementConfigOut:
    """Update DB-configured condition evidence requirements."""
    cfg = resolve_evidence_config(db)
    if payload.min_photo_count is not None:
        cfg.min_photo_count = payload.min_photo_count
    if payload.max_photo_count is not None:
        cfg.max_photo_count = payload.max_photo_count
    if cfg.max_photo_count < cfg.min_photo_count:
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="max_photo_count must be >= min_photo_count.",
            status_code=400,
        )
    if payload.max_video_count is not None:
        cfg.max_video_count = payload.max_video_count
    if payload.max_file_size_bytes is not None:
        cfg.max_file_size_bytes = payload.max_file_size_bytes
    if payload.allowed_mime_types is not None:
        cfg.allowed_mime_types_json = payload.allowed_mime_types
    if payload.upload_expiry_seconds is not None:
        cfg.upload_expiry_seconds = payload.upload_expiry_seconds

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="EVIDENCE_POLICY_UPDATED",
        entity_type="evidence_requirement_config",
        entity_id=cfg.id,
        metadata={"code": cfg.code},
    )
    db.commit()
    db.refresh(cfg)
    return EvidenceRequirementConfigOut(
        id=cfg.id,
        code=cfg.code,
        name=cfg.name,
        min_photo_count=cfg.min_photo_count,
        max_photo_count=cfg.max_photo_count,
        max_video_count=cfg.max_video_count,
        max_file_size_bytes=cfg.max_file_size_bytes,
        allowed_mime_types=list(cfg.allowed_mime_types_json or []),
        upload_expiry_seconds=cfg.upload_expiry_seconds,
        is_default=cfg.is_default,
        is_active=cfg.is_active,
    )


@router.post("/evidence/cleanup-expired", response_model=EvidenceCleanupOut)
def post_cleanup_expired_evidence(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> EvidenceCleanupOut:
    """Clean up abandoned expired PENDING_UPLOAD evidence objects."""
    expired_count = cleanup_expired_evidence_uploads(db, storage=storage)
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="EVIDENCE_ABANDONED_CLEANUP",
        entity_type="rental_evidence",
        entity_id="batch",
        metadata={"expired_count": expired_count},
    )
    db.commit()
    return EvidenceCleanupOut(expired_count=expired_count)


@router.get("/reviews", response_model=list[RentalReviewOut])
def list_admin_reviews(
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalReviewOut]:
    """List all reviews including reported/hidden items for Admin moderation."""
    rows = list(
        db.scalars(
            select(RentalReview)
            .options(
                selectinload(RentalReview.reviewer).selectinload(User.profile),
                selectinload(RentalReview.reviewee).selectinload(User.profile),
            )
            .order_by(RentalReview.created_at.desc())
        ).all()
    )
    return [RentalReviewOut.model_validate(serialize_review(r)) for r in rows]


@router.get("/reviews/reports", response_model=list[ReviewReportOut])
def list_admin_review_reports(
    db: Annotated[Session, Depends(get_db)],
) -> list[ReviewReportOut]:
    """View reported inappropriate reviews queue."""
    return [ReviewReportOut.model_validate(r) for r in list_review_reports_for_admin(db)]


@router.patch("/reviews/{review_id}/moderate", response_model=RentalReviewOut)
def patch_admin_moderate_review(
    review_id: UUID,
    payload: AdminReviewModerationRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> RentalReviewOut:
    """Approve, hide, or remove a reported review with audit logging."""
    return RentalReviewOut.model_validate(
        admin_moderate_review(
            db,
            review_id=review_id,
            admin_id=auth_ctx.user.id,
            payload=payload,
        )
    )


@router.get("/disputes", response_model=list[AdminDisputeOut])
def list_admin_disputes(
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[DisputeStatus | None, Query(alias="status")] = None,
    category: Annotated[DisputeCategory | None, Query()] = None,
) -> list[AdminDisputeOut]:
    """Filter and monitor all rental disputes with internal admin notes."""
    return [
        AdminDisputeOut.model_validate(d)
        for d in list_disputes_for_admin(db, status_filter=status_filter, category_filter=category)
    ]


@router.get("/disputes/{dispute_id}", response_model=AdminDisputeOut)
def get_admin_dispute(
    dispute_id: UUID,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDisputeOut:
    """Inspect full dispute record, evidence, and internal admin notes."""
    return AdminDisputeOut.model_validate(
        get_dispute_detail(db, dispute_id=dispute_id, viewer_id=auth_ctx.user.id, is_admin=True)
    )


@router.patch("/disputes/{dispute_id}", response_model=AdminDisputeOut)
def patch_admin_dispute(
    dispute_id: UUID,
    payload: AdminDisputeUpdateRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDisputeOut:
    """Assign, request info, update status, resolve/reject/close a dispute."""
    return AdminDisputeOut.model_validate(
        admin_update_dispute(
            db,
            dispute_id=dispute_id,
            admin_id=auth_ctx.user.id,
            payload=payload,
        )
    )


@router.post("/disputes/{dispute_id}/messages", response_model=AdminDisputeOut)
def post_admin_dispute_message(
    dispute_id: UUID,
    payload: DisputeMessageCreateRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AdminDisputeOut:
    """Post a participant-visible message or internal admin note on a dispute."""
    return AdminDisputeOut.model_validate(
        add_dispute_message(
            db,
            dispute_id=dispute_id,
            actor_id=auth_ctx.user.id,
            is_admin=True,
            payload=payload,
        )
    )


@router.get("/categories", response_model=list[CategoryOut])
def list_admin_categories_route(
    db: Annotated[Session, Depends(get_db)],
) -> list[CategoryOut]:
    """List all categories and subcategories (including inactive) for Admin management."""
    return admin_list_categories(db)


@router.post(
    "/categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_admin_category_route(
    payload: CategoryCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> CategoryOut:
    """Create a main category or subcategory with icons, image, and attribute schema."""
    created = admin_create_category(db, payload=payload)
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="CATEGORY_CREATED",
        entity_type="category",
        entity_id=created.id,
        metadata={
            "slug": created.slug,
            "parent_id": str(created.parent_id) if created.parent_id else None,
        },
    )
    db.commit()
    return created


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_admin_category_route(
    category_id: UUID,
    payload: CategoryUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> CategoryOut:
    """Update category metadata, attributes, or active state."""
    updated = admin_update_category(db, category_id=category_id, payload=payload)
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="CATEGORY_UPDATED",
        entity_type="category",
        entity_id=updated.id,
        metadata={"slug": updated.slug, "is_active": updated.is_active},
    )
    db.commit()
    return updated


@router.get("/items", response_model=list[ItemOut])
def list_admin_items_route(
    db: Annotated[Session, Depends(get_db)],
    is_active: Annotated[bool | None, Query()] = None,
) -> list[ItemOut]:
    """List all active and paused catalog listings for Admin moderation."""
    stmt = (
        select(Item)
        .options(
            selectinload(Item.owner).selectinload(User.profile),
            selectinload(Item.media_items),
            selectinload(Item.availability_blocks),
            selectinload(Item.category_rel),
            selectinload(Item.subcategory_rel),
        )
        .order_by(Item.created_at.desc())
    )
    if is_active is not None:
        stmt = stmt.where(Item.is_active.is_(is_active))
    rows = list(db.scalars(stmt).all())
    return [serialize_item(item, include_exact_location=True) for item in rows]


@router.patch("/items/{item_id}/moderation", response_model=ItemOut)
def moderate_admin_item_route(
    item_id: UUID,
    is_active: Annotated[bool, Query()],
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> ItemOut:
    """Pause or restore a marketplace listing during Admin moderation."""
    item = db.scalar(
        select(Item)
        .options(
            selectinload(Item.owner).selectinload(User.profile),
            selectinload(Item.media_items),
            selectinload(Item.availability_blocks),
            selectinload(Item.category_rel),
            selectinload(Item.subcategory_rel),
        )
        .where(Item.id == item_id)
    )
    if item is None:
        raise AnytimeError(
            code="ITEM_NOT_FOUND",
            message="Listing was not found.",
            status_code=404,
        )
    item.is_active = is_active
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="ITEM_MODERATION_UPDATED",
        entity_type="item",
        entity_id=item.id,
        metadata={"is_active": is_active},
    )
    db.commit()
    db.refresh(item)
    return serialize_item(item, include_exact_location=True)


@router.get("/rentals", response_model=list[RentalOut])
def list_admin_rentals_route(
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalOut]:
    """Monitor all platform rental agreements and fulfillment progress."""
    rows = list(
        db.scalars(
            select(Rental)
            .options(
                selectinload(Rental.owner).selectinload(User.profile),
                selectinload(Rental.renter).selectinload(User.profile),
                selectinload(Rental.rental_pass),
                selectinload(Rental.events),
            )
            .order_by(Rental.created_at.desc())
        ).all()
    )
    return [serialize_rental(r) for r in rows]


# ---------------------------------------------------------------------------
# Trust, Verification Review, Chat Moderation, User Suspension & Observability
# ---------------------------------------------------------------------------


@router.patch("/users/{user_id}/admin-scope")
def patch_admin_user_scope(
    user_id: UUID,
    payload: AdminScopeUpdateRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(require_admin_scopes(AdminPermissionScope.SUPER_ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Assign granular Admin permission scope (SUPER_ADMIN only)."""
    assignment = db.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.role == UserRole.ADMIN.value,
            UserRoleAssignment.is_active.is_(True),
        )
    )
    if assignment is None:
        raise AnytimeError(
            code="ADMIN_ROLE_NOT_FOUND",
            message="Target user does not hold an active ADMIN role.",
            status_code=404,
        )
    prev_scope = assignment.admin_scope
    assignment.admin_scope = payload.admin_scope.value
    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="ADMIN_SCOPE_UPDATED",
        entity_type="user",
        entity_id=user_id,
        metadata={
            "from_scope": prev_scope,
            "to_scope": payload.admin_scope.value,
            "reason": payload.reason.strip(),
        },
    )
    db.commit()
    return {"user_id": str(user_id), "admin_scope": assignment.admin_scope}


@router.post("/users/{user_id}/suspend")
def post_suspend_or_unsuspend_user(
    user_id: UUID,
    payload: AdminUserSuspensionRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Suspend or unsuspend an account cleanly and revoke all active sessions immediately."""
    if user_id == auth_ctx.user.id:
        raise AnytimeError(
            code="CANNOT_SUSPEND_SELF",
            message="Administrators cannot suspend their own account.",
            status_code=400,
        )
    target = db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise AnytimeError(code="USER_NOT_FOUND", message="User not found.", status_code=404)

    now = datetime.now(UTC)
    if payload.suspended:
        target.suspended_at = now
        target.suspension_reason = payload.reason.strip()
        target.suspended_by_admin_id = auth_ctx.user.id
        sessions = list(
            db.scalars(
                select(AuthSession).where(
                    AuthSession.user_id == target.id,
                    AuthSession.revoked_at.is_(None),
                )
            ).all()
        )
        for sess in sessions:
            sess.revoked_at = now
            sess.revoked_reason = "ACCOUNT_SUSPENDED"
    else:
        target.suspended_at = None
        target.suspension_reason = None
        target.suspended_by_admin_id = None

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="USER_SUSPENDED" if payload.suspended else "USER_UNSUSPENDED",
        entity_type="user",
        entity_id=target.id,
        metadata={"reason": payload.reason.strip()},
    )
    record_security_event(
        db,
        event_type="ACCOUNT_SUSPENDED" if payload.suspended else "ACCOUNT_UNSUSPENDED",
        severity=SecurityEventSeverity.WARN,
        user_id=target.id,
        details={"admin_id": str(auth_ctx.user.id), "reason": payload.reason.strip()},
    )
    db.commit()
    cache_delete(f"public_profile:{target.id}")
    return {
        "user_id": str(target.id),
        "suspended": payload.suspended,
        "suspended_at": target.suspended_at.isoformat() if target.suspended_at else None,
    }


@router.get("/verifications", response_model=list[UserVerificationOut])
def get_admin_verifications(
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[VerificationStatus | None, Query(alias="status")] = None,
    scope: Annotated[VerificationScope | None, Query()] = None,
) -> list[UserVerificationOut]:
    """List identity and partner verification requests for authorized Trust Admins only."""
    return admin_list_verifications(
        db, status_filter=status_filter, scope_filter=scope
    )


@router.post(
    "/verifications/{verification_id}/document-url",
    response_model=AdminVerificationDocumentUrlOut,
)
def post_admin_verification_document_url(
    verification_id: UUID,
    payload: AdminVerificationAccessRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> AdminVerificationDocumentUrlOut:
    """Issue short-lived KYC document download URL only with logged reason & trust scope."""
    return admin_get_verification_document_url(
        db,
        verification_id=verification_id,
        admin_auth=auth_ctx,
        reason=payload.reason,
        storage=storage,
        settings=settings,
    )


@router.patch("/verifications/{verification_id}", response_model=UserVerificationOut)
def patch_admin_decide_verification(
    verification_id: UUID,
    payload: AdminVerificationDecisionRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserVerificationOut:
    """Approve, reject, or request resubmission on identity/partner verification."""
    return admin_decide_verification(
        db,
        verification_id=verification_id,
        admin_auth=auth_ctx,
        payload=payload,
        settings=settings,
    )


@router.get("/chat/reports", response_model=list[ChatReportOut])
def get_admin_chat_reports(
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[ChatReportStatus | None, Query(alias="status")] = None,
) -> list[ChatReportOut]:
    """List delivery chat abuse reports for Trust & Safety review."""
    return admin_list_chat_reports(db, status_filter=status_filter)


@router.post("/chat/reports/{report_id}/transcript", response_model=list[ChatMessageOut])
def post_admin_chat_transcript(
    report_id: UUID,
    payload: AdminChatTranscriptRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChatMessageOut]:
    """Inspect reported chat transcript strictly with explicit logged reason & Trust scope."""
    return admin_get_chat_transcript(
        db,
        report_id=report_id,
        admin_auth=auth_ctx,
        reason=payload.reason,
    )


@router.patch("/chat/reports/{report_id}", response_model=ChatReportOut)
def patch_admin_moderate_chat_report(
    report_id: UUID,
    payload: AdminChatModerationRequest,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.TRUST_MODERATOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatReportOut:
    """Resolve a reported chat thread and optionally freeze/close conversation."""
    return admin_moderate_chat_report(
        db,
        report_id=report_id,
        admin_auth=auth_ctx,
        payload=payload,
        settings=settings,
    )


@router.get("/security/events", response_model=list[SecurityEventOut])
def get_admin_security_events(
    _auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    severity: Annotated[SecurityEventSeverity | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[SecurityEventOut]:
    """List redacted security audit events for Security Auditors and Super Admins."""
    stmt = select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(limit)
    if severity is not None:
        stmt = stmt.where(SecurityEvent.severity == severity.value)
    rows = list(db.scalars(stmt).all())
    return [
        SecurityEventOut(
            id=ev.id,
            user_id=ev.user_id,
            event_type=ev.event_type,
            severity=SecurityEventSeverity(ev.severity),
            masked_ip=mask_ip_address(ev.ip_address),
            request_id=ev.request_id,
            details=redact_sensitive_dict(ev.details_json),
            created_at=ensure_utc(ev.created_at),
        )
        for ev in rows
    ]


@router.get("/observability/metrics")
def get_admin_observability_metrics(
    _auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    """Live API latency percentiles, DB pool telemetry, Redis health, and WS metrics."""
    return observability.snapshot(settings)


@router.post("/retention/purge", response_model=AdminRetentionRunOut)
def post_admin_retention_purge(
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_admin_scopes(
                AdminPermissionScope.SECURITY_AUDITOR,
                AdminPermissionScope.SUPER_ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> AdminRetentionRunOut:
    """Enforce configured retention policies across notifications, chat history, and KYC docs."""
    now = datetime.now(UTC)

    expired_notifs = int(
        db.execute(
            delete(Notification).where(
                Notification.expires_at.is_not(None),
                Notification.expires_at <= now,
            )
        ).rowcount
        or 0
    )

    expired_convs = list(
        db.scalars(
            select(DeliveryConversation).where(
                DeliveryConversation.retention_until.is_not(None),
                DeliveryConversation.retention_until <= now,
            )
        ).all()
    )
    redacted_msgs = 0
    for conv in expired_convs:
        msgs = list(
            db.scalars(
                select(DeliveryChatMessage).where(
                    DeliveryChatMessage.conversation_id == conv.id,
                    DeliveryChatMessage.deleted_at.is_(None),
                )
            ).all()
        )
        for msg in msgs:
            msg.body = "[Expired by retention policy]"
            msg.deleted_at = now
            redacted_msgs += 1

    expired_kyc = list(
        db.scalars(
            select(UserVerification).where(
                UserVerification.retention_expires_at.is_not(None),
                UserVerification.retention_expires_at <= now,
                UserVerification.purged_at.is_(None),
                UserVerification.document_object_key.is_not(None),
            )
        ).all()
    )
    purged_kyc = 0
    for ver in expired_kyc:
        if ver.document_object_key:
            storage.delete_object(object_key=ver.document_object_key)
        ver.purged_at = now
        ver.document_object_key = None
        purged_kyc += 1

    _record_admin_audit(
        db,
        admin_id=auth_ctx.user.id,
        action="RETENTION_PURGE_EXECUTED",
        entity_type="system_retention",
        entity_id="policy",
        metadata={
            "expired_notifications_deleted": expired_notifs,
            "expired_chat_messages_redacted": redacted_msgs,
            "expired_kyc_objects_purged": purged_kyc,
        },
    )
    db.commit()
    return AdminRetentionRunOut(
        expired_notifications_deleted=expired_notifs,
        expired_chat_messages_redacted=redacted_msgs,
        expired_kyc_objects_purged=purged_kyc,
        ran_at=now,
    )
