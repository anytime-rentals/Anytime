from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import DeliveryApprovalStatus, UserRole
from app.core.exceptions import AnytimeError
from app.models import DeliveryPartnerProfile, User


def service_area_matches(*, partner_service_area: str, job_city: str, job_area: str) -> bool:
    """Check case-insensitive overlap between partner service area and job city/area."""
    partner_norm = partner_service_area.strip().lower()
    city_norm = job_city.strip().lower()
    area_norm = job_area.strip().lower()
    if not partner_norm:
        return False
    return (
        partner_norm == city_norm
        or partner_norm in city_norm
        or city_norm in partner_norm
        or partner_norm in area_norm
        or area_norm in partner_norm
    )


def assert_partner_eligible(
    db: Session,
    *,
    partner_user_id: UUID,
    job_city: str | None = None,
    job_area: str | None = None,
    require_available: bool = True,
) -> tuple[User, DeliveryPartnerProfile]:
    """Verify partner holds DELIVERY_PARTNER role, is APPROVED, available, and matches area."""
    user = db.scalar(
        select(User)
        .options(
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.id == partner_user_id)
    )
    if user is None or not user.is_active:
        raise AnytimeError(
            code="PARTNER_INACTIVE",
            message="Delivery partner account is inactive.",
            status_code=403,
        )

    has_partner_role = any(
        r.role == UserRole.DELIVERY_PARTNER.value and r.is_active
        for r in user.role_assignments
    )
    if not has_partner_role or user.delivery_partner_profile is None:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Account does not hold an active Delivery Partner profile.",
            status_code=403,
        )

    profile = user.delivery_partner_profile
    if profile.approval_status != DeliveryApprovalStatus.APPROVED.value:
        raise AnytimeError(
            code="PARTNER_NOT_APPROVED",
            message=f"Partner status is {profile.approval_status}; approval is required.",
            status_code=403,
        )

    if require_available and not profile.is_available:
        raise AnytimeError(
            code="PARTNER_UNAVAILABLE",
            message="Partner availability is currently turned off.",
            status_code=409,
        )

    if job_city is not None and job_area is not None:
        if not service_area_matches(
            partner_service_area=profile.service_area,
            job_city=job_city,
            job_area=job_area,
        ):
            raise AnytimeError(
                code="SERVICE_AREA_MISMATCH",
                message="Job location is outside this partner's configured service area.",
                status_code=403,
            )

    return user, profile
