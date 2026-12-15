from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import FulfillmentMode, UserRole
from app.database import get_db
from app.modules.delivery.job_service import (
    accept_delivery_job,
    create_delivery_complaint,
    fail_delivery_job,
    get_job_detail,
    get_partner_summary,
    list_available_jobs_for_partner,
    list_jobs_for_partner,
    list_jobs_for_rental_participant,
    mark_in_transit,
    mark_partner_to_pickup,
    reject_delivery_job,
)
from app.modules.delivery.pricing_service import get_delivery_quote_for_item_id
from app.modules.delivery.verification_service import (
    initiate_collection_otp,
    initiate_delivery_otp,
    verify_collection_otp,
    verify_delivery_otp,
)
from app.schemas import (
    DeliveryComplaintCreateRequest,
    DeliveryComplaintOut,
    DeliveryJobActionReasonRequest,
    DeliveryJobOut,
    DeliveryOtpInitiateOut,
    DeliveryOtpVerifyRequest,
    DeliveryPartnerSummaryOut,
    DeliveryQuoteOut,
)

router = APIRouter(prefix="/delivery", tags=["delivery"])


@router.get("/quote", response_model=DeliveryQuoteOut)
def get_delivery_quote(
    item_id: Annotated[UUID, Query()],
    db: Annotated[Session, Depends(get_db)],
    pickup_mode: Annotated[FulfillmentMode, Query()] = FulfillmentMode.SELF,
    return_mode: Annotated[FulfillmentMode, Query()] = FulfillmentMode.SELF,
    delivery_lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    delivery_lng: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
) -> DeliveryQuoteOut:
    """Calculate separate pickup and return delivery charges prior to confirmation."""
    return get_delivery_quote_for_item_id(
        db,
        item_id=item_id,
        pickup_mode=pickup_mode,
        return_mode=return_mode,
        delivery_lat=delivery_lat,
        delivery_lng=delivery_lng,
    )


@router.get("/jobs/available", response_model=list[DeliveryJobOut])
def get_available_jobs(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryJobOut]:
    """List open/offered delivery jobs matching this approved partner's service area."""
    return list_available_jobs_for_partner(db, partner_id=auth_ctx.user.id)


@router.get("/jobs/mine", response_model=list[DeliveryJobOut])
def get_my_jobs(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryJobOut]:
    """List jobs assigned or offered to the authenticated delivery partner."""
    return list_jobs_for_partner(db, partner_id=auth_ctx.user.id)


@router.get("/summary", response_model=DeliveryPartnerSummaryOut)
def get_my_partner_summary(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPartnerSummaryOut:
    """Return job counts and recorded completed delivery fees for partner dashboard."""
    return get_partner_summary(db, partner_id=auth_ctx.user.id)


@router.get("/rentals/{rental_id}/jobs", response_model=list[DeliveryJobOut])
def get_rental_delivery_jobs(
    rental_id: UUID,
    auth_ctx: Annotated[
        AuthContext, Depends(require_roles(UserRole.OWNER, UserRole.RENTER))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryJobOut]:
    """Retrieve delivery leg status and progress for Owner or Renter."""
    return list_jobs_for_rental_participant(
        db,
        rental_id=rental_id,
        user_id=auth_ctx.user.id,
    )


@router.get("/jobs/{job_id}", response_model=DeliveryJobOut)
def get_delivery_job(
    job_id: UUID,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_roles(
                UserRole.DELIVERY_PARTNER,
                UserRole.OWNER,
                UserRole.RENTER,
                UserRole.ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Get delivery job detail with privacy enforcement per caller role."""
    return get_job_detail(
        db,
        job_id=job_id,
        viewer_user_id=auth_ctx.user.id,
        is_admin=UserRole.ADMIN in auth_ctx.roles,
    )


@router.post("/jobs/{job_id}/accept", response_model=DeliveryJobOut)
def post_accept_job(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Atomically accept a pending or offered delivery job."""
    return accept_delivery_job(db, partner_id=auth_ctx.user.id, job_id=job_id)


@router.post("/jobs/{job_id}/reject", response_model=DeliveryJobOut)
def post_reject_job(
    job_id: UUID,
    payload: DeliveryJobActionReasonRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Reject or release a pre-collection job back to PENDING_ASSIGNMENT."""
    return reject_delivery_job(
        db,
        partner_id=auth_ctx.user.id,
        job_id=job_id,
        reason=payload.reason,
    )


@router.post("/jobs/{job_id}/en-route-pickup", response_model=DeliveryJobOut)
def post_en_route_pickup(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Transition ACCEPTED job to PARTNER_TO_PICKUP."""
    return mark_partner_to_pickup(db, partner_id=auth_ctx.user.id, job_id=job_id)


@router.post("/jobs/{job_id}/collection/initiate", response_model=DeliveryOtpInitiateOut)
def post_initiate_collection(
    job_id: UUID,
    auth_ctx: Annotated[
        AuthContext, Depends(require_roles(UserRole.OWNER, UserRole.RENTER))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryOtpInitiateOut:
    """Sender initiates collection OTP for courier handover."""
    return initiate_collection_otp(
        db,
        actor_id=auth_ctx.user.id,
        job_id=job_id,
        settings=settings,
    )


@router.post("/jobs/{job_id}/collection/verify", response_model=DeliveryJobOut)
def post_verify_collection(
    job_id: UUID,
    payload: DeliveryOtpVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryJobOut:
    """Assigned partner verifies collection OTP -> ITEM_COLLECTED."""
    return verify_collection_otp(
        db,
        partner_id=auth_ctx.user.id,
        job_id=job_id,
        otp=payload.otp,
        settings=settings,
    )


@router.post("/jobs/{job_id}/in-transit", response_model=DeliveryJobOut)
def post_in_transit(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Transition ITEM_COLLECTED job to IN_TRANSIT."""
    return mark_in_transit(db, partner_id=auth_ctx.user.id, job_id=job_id)


@router.post("/jobs/{job_id}/delivery/initiate", response_model=DeliveryOtpInitiateOut)
def post_initiate_delivery_otp(
    job_id: UUID,
    auth_ctx: Annotated[
        AuthContext, Depends(require_roles(UserRole.OWNER, UserRole.RENTER))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryOtpInitiateOut:
    """Recipient initiates delivery completion OTP."""
    return initiate_delivery_otp(
        db,
        actor_id=auth_ctx.user.id,
        job_id=job_id,
        settings=settings,
    )


@router.post("/jobs/{job_id}/delivery/verify", response_model=DeliveryJobOut)
def post_verify_delivery_otp(
    job_id: UUID,
    payload: DeliveryOtpVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryJobOut:
    """Assigned partner verifies delivery OTP -> DELIVERED/RETURNED_TO_ORIGIN + Rental update."""
    return verify_delivery_otp(
        db,
        partner_id=auth_ctx.user.id,
        job_id=job_id,
        otp=payload.otp,
        settings=settings,
    )


@router.post("/jobs/{job_id}/fail", response_model=DeliveryJobOut)
def post_fail_job(
    job_id: UUID,
    payload: DeliveryJobActionReasonRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryJobOut:
    """Report failed delivery attempt without mutating rental fulfillment state."""
    return fail_delivery_job(
        db,
        partner_id=auth_ctx.user.id,
        job_id=job_id,
        reason=payload.reason,
    )


@router.post(
    "/jobs/{job_id}/complaints",
    response_model=DeliveryComplaintOut,
    status_code=status.HTTP_201_CREATED,
)
def post_delivery_complaint(
    job_id: UUID,
    payload: DeliveryComplaintCreateRequest,
    auth_ctx: Annotated[
        AuthContext, Depends(require_roles(UserRole.OWNER, UserRole.RENTER))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryComplaintOut:
    """Owner or Renter files a delivery complaint."""
    return create_delivery_complaint(
        db,
        user_id=auth_ctx.user.id,
        job_id=job_id,
        payload=payload,
    )
