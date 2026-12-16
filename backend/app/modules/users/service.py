from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import DeliveryApprovalStatus, UserRole
from app.core.exceptions import AnytimeError
from app.core.security import create_access_token
from app.models import User
from app.schemas import (
    DeliveryPartnerProfileOut,
    DeliveryPartnerProfileUpdateRequest,
    TokenPair,
    UserProfileOut,
    UserProfileUpdateRequest,
    UserSummaryOut,
)
from app.services.redis_service import cache_delete


def serialize_user_summary(user: User) -> UserSummaryOut:
    """Build canonical UserSummaryOut from a loaded User ORM instance."""
    granted_roles = [
        UserRole(assignment.role)
        for assignment in user.role_assignments
        if assignment.is_active
    ]
    active_role = UserRole(user.active_role)
    if granted_roles and active_role not in granted_roles:
        active_role = granted_roles[0]

    profile_obj = user.profile
    profile_out = UserProfileOut(
        full_name=profile_obj.full_name if profile_obj else "",
        display_name=profile_obj.display_name if profile_obj else None,
        bio=profile_obj.bio if profile_obj else None,
        city=profile_obj.city if profile_obj else None,
        neighborhood=profile_obj.neighborhood if profile_obj else None,
        avatar_url=profile_obj.avatar_url if profile_obj else None,
        avatar_thumb_url=profile_obj.avatar_thumb_url if profile_obj else None,
        preferred_city=profile_obj.preferred_city if profile_obj else None,
        preferred_lat=profile_obj.preferred_lat if profile_obj else None,
        preferred_lng=profile_obj.preferred_lng if profile_obj else None,
        show_neighborhood_publicly=(
            profile_obj.show_neighborhood_publicly if profile_obj else True
        ),
        allow_public_reviews=(
            profile_obj.allow_public_reviews if profile_obj else True
        ),
    )

    partner_out: DeliveryPartnerProfileOut | None = None
    if user.delivery_partner_profile is not None:
        dp = user.delivery_partner_profile
        partner_out = DeliveryPartnerProfileOut(
            vehicle_type=dp.vehicle_type,
            vehicle_details=dp.vehicle_details,
            service_area=dp.service_area,
            license_number=dp.license_number,
            verification_doc_ref=dp.verification_doc_ref,
            contact_phone=dp.contact_phone,
            is_available=dp.is_available,
            approval_status=DeliveryApprovalStatus(dp.approval_status),
            rejection_reason=dp.rejection_reason,
        )

    return UserSummaryOut(
        id=user.id,
        email=user.email,
        phone=user.phone,
        active_role=active_role,
        roles=granted_roles,
        is_verified=user.is_verified,
        email_verified=user.email_verified,
        phone_verified=user.phone_verified,
        is_active=user.is_active,
        suspended_at=user.suspended_at,
        created_at=ensure_utc(user.created_at),
        profile=profile_out,
        delivery_partner_profile=partner_out,
    )


def update_current_user_profile(
    db: Session,
    auth_ctx: AuthContext,
    payload: UserProfileUpdateRequest,
) -> UserSummaryOut:
    """Update shared profile and optional phone for the authenticated user."""
    user = auth_ctx.user
    if payload.phone is not None and payload.phone != user.phone:
        existing_phone = db.scalar(
            select(User).where(User.phone == payload.phone, User.id != user.id)
        )
        if existing_phone is not None:
            raise AnytimeError(
                code="PHONE_ALREADY_EXISTS",
                message="Phone number is already linked to another account.",
                status_code=409,
            )
        user.phone = payload.phone
        user.phone_verified = False

    if user.profile is not None:
        for field in (
            "full_name",
            "display_name",
            "bio",
            "city",
            "neighborhood",
            "avatar_url",
            "avatar_thumb_url",
            "preferred_city",
            "preferred_lat",
            "preferred_lng",
            "show_neighborhood_publicly",
            "allow_public_reviews",
        ):
            value = getattr(payload, field)
            if value is not None:
                setattr(user.profile, field, value)

    db.commit()
    db.refresh(user)
    cache_delete(f"public_profile:{user.id}")
    return serialize_user_summary(user)


def switch_active_role(
    db: Session,
    auth_ctx: AuthContext,
    *,
    target_role: UserRole,
    settings: Settings,
) -> tuple[UserSummaryOut, TokenPair]:
    """Switch active workspace role if granted on this unified account."""
    if target_role not in auth_ctx.roles:
        raise AnytimeError(
            code="FORBIDDEN",
            message=f"Account does not hold the {target_role.value} role.",
            status_code=403,
        )

    auth_ctx.user.active_role = target_role.value
    auth_ctx.session.active_role = target_role.value
    db.commit()
    db.refresh(auth_ctx.user)

    access_token, expires_at = create_access_token(
        user_id=auth_ctx.user.id,
        session_id=auth_ctx.session.id,
        active_role=target_role.value,
        roles=[r.value for r in auth_ctx.roles],
        settings=settings,
    )
    tokens = TokenPair(
        access_token=access_token,
        refresh_token="",
        expires_at=expires_at,
        session_id=auth_ctx.session.id,
    )
    return serialize_user_summary(auth_ctx.user), tokens


def update_delivery_partner_profile(
    db: Session,
    auth_ctx: AuthContext,
    payload: DeliveryPartnerProfileUpdateRequest,
) -> DeliveryPartnerProfileOut:
    """Update delivery partner operational fields without altering approval status."""
    partner_profile = auth_ctx.user.delivery_partner_profile
    if partner_profile is None:
        raise AnytimeError(
            code="PARTNER_PROFILE_NOT_FOUND",
            message="Delivery partner profile does not exist for this account.",
            status_code=404,
        )

    for field in (
        "vehicle_type",
        "vehicle_details",
        "service_area",
        "license_number",
        "verification_doc_ref",
        "contact_phone",
        "is_available",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(partner_profile, field, value)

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
