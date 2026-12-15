from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import RentalStatus, UserRole
from app.database import get_db
from app.modules.rentals.negotiation_service import (
    accept_and_confirm_negotiation,
    add_negotiation_message,
    cancel_negotiation,
    create_rental_request,
    get_negotiation_detail,
    list_negotiations,
    reject_negotiation,
    submit_counter_offer,
)
from app.modules.rentals.rental_service import (
    cancel_rental,
    get_participant_rental_pass,
    get_rental_detail,
    initiate_self_pickup,
    initiate_self_return,
    list_rentals_for_user,
    revoke_rental_pass,
    rotate_rental_pass,
    verify_participant_rental_pass,
    verify_self_pickup,
    verify_self_return,
)
from app.schemas import (
    ConfirmNegotiationResponse,
    CounterOfferCreate,
    NegotiationMessageCreate,
    NegotiationMessageOut,
    NegotiationOut,
    NegotiationRejectRequest,
    RentalCancelRequest,
    RentalEventOut,
    RentalOtpInitiateRequest,
    RentalOtpInitiateResponse,
    RentalOtpVerifyRequest,
    RentalOut,
    RentalPassRevokeRequest,
    RentalPassTokenOut,
    RentalPassVerifyOut,
    RentalPassVerifyRequest,
    RentalRequestCreate,
)

negotiations_router = APIRouter(prefix="/negotiations", tags=["negotiations"])
rentals_router = APIRouter(prefix="/rentals", tags=["rentals"])

_MARKETPLACE_ROLES = require_roles(UserRole.OWNER, UserRole.RENTER)


@negotiations_router.post(
    "",
    response_model=NegotiationOut,
    status_code=status.HTTP_201_CREATED,
)
def post_rental_request(
    payload: RentalRequestCreate,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.RENTER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> NegotiationOut:
    """Create a rental request and initial offer on a listing."""
    return create_rental_request(
        db,
        renter_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )


@negotiations_router.get("", response_model=list[NegotiationOut])
def get_my_negotiations(
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    direction: Annotated[Literal["all", "incoming", "outgoing"], Query()] = "all",
) -> list[NegotiationOut]:
    """List incoming (owner) and/or outgoing (renter) negotiations."""
    return list_negotiations(db, user_id=auth_ctx.user.id, direction=direction)


@negotiations_router.get("/{negotiation_id}", response_model=NegotiationOut)
def get_negotiation(
    negotiation_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> NegotiationOut:
    """Retrieve negotiation thread, immutable offer history, and messages."""
    return get_negotiation_detail(
        db, user_id=auth_ctx.user.id, negotiation_id=negotiation_id
    )


@negotiations_router.post(
    "/{negotiation_id}/messages",
    response_model=NegotiationMessageOut,
    status_code=status.HTTP_201_CREATED,
)
def post_negotiation_message(
    negotiation_id: UUID,
    payload: NegotiationMessageCreate,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> NegotiationMessageOut:
    """Send a message inside an active negotiation thread."""
    return add_negotiation_message(
        db,
        user_id=auth_ctx.user.id,
        negotiation_id=negotiation_id,
        message_text=payload.message_text,
    )


@negotiations_router.post(
    "/{negotiation_id}/counter-offer",
    response_model=NegotiationOut,
)
def post_counter_offer(
    negotiation_id: UUID,
    payload: CounterOfferCreate,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> NegotiationOut:
    """Submit an immutable counter-offer superseding the current pending offer."""
    return submit_counter_offer(
        db,
        user_id=auth_ctx.user.id,
        negotiation_id=negotiation_id,
        payload=payload,
        settings=settings,
    )


@negotiations_router.post("/{negotiation_id}/reject", response_model=NegotiationOut)
def post_reject_negotiation(
    negotiation_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    payload: NegotiationRejectRequest | None = None,
) -> NegotiationOut:
    """Reject an active negotiation request or counter-offer."""
    return reject_negotiation(
        db,
        user_id=auth_ctx.user.id,
        negotiation_id=negotiation_id,
        reason=payload.reason if payload else None,
    )


@negotiations_router.post("/{negotiation_id}/cancel", response_model=NegotiationOut)
def post_cancel_negotiation(
    negotiation_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> NegotiationOut:
    """Cancel an unaccepted negotiation request."""
    return cancel_negotiation(
        db, user_id=auth_ctx.user.id, negotiation_id=negotiation_id
    )


@negotiations_router.post(
    "/{negotiation_id}/accept",
    response_model=ConfirmNegotiationResponse,
)
def post_accept_negotiation(
    negotiation_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConfirmNegotiationResponse:
    """Accept counterparty's pending offer -> atomically confirm Rental + Pass + lock dates."""
    return accept_and_confirm_negotiation(
        db,
        user_id=auth_ctx.user.id,
        negotiation_id=negotiation_id,
        settings=settings,
    )


@rentals_router.get("", response_model=list[RentalOut])
def get_rentals(
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[Literal["all", "owner", "renter"], Query()] = "all",
    status_filter: Annotated[RentalStatus | None, Query(alias="status")] = None,
) -> list[RentalOut]:
    """List confirmed/active/historical rentals for the authenticated user."""
    return list_rentals_for_user(
        db,
        user_id=auth_ctx.user.id,
        role_filter=role,
        status_filter=status_filter,
    )


@rentals_router.get("/{rental_id}", response_model=RentalOut)
def get_rental(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> RentalOut:
    """Retrieve confirmed rental detail for authorized participant."""
    return get_rental_detail(db, user_id=auth_ctx.user.id, rental_id=rental_id)


@rentals_router.get("/{rental_id}/events", response_model=list[RentalEventOut])
def get_rental_events(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalEventOut]:
    """Retrieve auditable lifecycle events for a rental."""
    return get_rental_detail(db, user_id=auth_ctx.user.id, rental_id=rental_id).events


@rentals_router.get("/{rental_id}/pass", response_model=RentalPassTokenOut)
def get_rental_pass(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalPassTokenOut:
    """Retrieve active Rental Pass token for authorized owner or renter."""
    return get_participant_rental_pass(
        db,
        user_id=auth_ctx.user.id,
        rental_id=rental_id,
        settings=settings,
    )


@rentals_router.post("/{rental_id}/pass/verify", response_model=RentalPassVerifyOut)
def post_verify_rental_pass(
    rental_id: UUID,
    payload: RentalPassVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> RentalPassVerifyOut:
    """Verify a presented Rental Pass token."""
    return verify_participant_rental_pass(
        db,
        user_id=auth_ctx.user.id,
        rental_id=rental_id,
        pass_token=payload.rental_pass_token,
    )


@rentals_router.post("/{rental_id}/pass/revoke", response_model=RentalOut)
def post_revoke_rental_pass(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    payload: RentalPassRevokeRequest | None = None,
) -> RentalOut:
    """Revoke active Rental Pass."""
    return revoke_rental_pass(
        db,
        user_id=auth_ctx.user.id,
        rental_id=rental_id,
        reason=payload.reason if payload else None,
    )


@rentals_router.post("/{rental_id}/pass/rotate", response_model=RentalPassTokenOut)
def post_rotate_rental_pass(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalPassTokenOut:
    """Rotate Rental Pass token (invalidating the prior token)."""
    return rotate_rental_pass(
        db,
        user_id=auth_ctx.user.id,
        rental_id=rental_id,
        settings=settings,
    )


@rentals_router.post("/{rental_id}/cancel", response_model=RentalOut)
def post_cancel_rental(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    payload: RentalCancelRequest | None = None,
) -> RentalOut:
    """Cancel an unfulfilled rental and release its availability block."""
    return cancel_rental(
        db,
        user_id=auth_ctx.user.id,
        rental_id=rental_id,
        reason=payload.reason if payload else None,
    )


@rentals_router.post(
    "/{rental_id}/pickup/initiate",
    response_model=RentalOtpInitiateResponse,
)
def post_initiate_pickup(
    rental_id: UUID,
    payload: RentalOtpInitiateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalOtpInitiateResponse:
    """Owner initiates SELF pickup handover and generates pickup OTP."""
    return initiate_self_pickup(
        db,
        owner_id=auth_ctx.user.id,
        rental_id=rental_id,
        pass_token=payload.rental_pass_token,
        settings=settings,
    )


@rentals_router.post("/{rental_id}/pickup/verify", response_model=RentalOut)
def post_verify_pickup(
    rental_id: UUID,
    payload: RentalOtpVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.RENTER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalOut:
    """Renter completes SELF pickup OTP verification -> ACTIVE."""
    return verify_self_pickup(
        db,
        renter_id=auth_ctx.user.id,
        rental_id=rental_id,
        otp=payload.otp,
        pass_token=payload.rental_pass_token,
        settings=settings,
    )


@rentals_router.post(
    "/{rental_id}/return/initiate",
    response_model=RentalOtpInitiateResponse,
)
def post_initiate_return(
    rental_id: UUID,
    payload: RentalOtpInitiateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.RENTER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalOtpInitiateResponse:
    """Renter initiates SELF return and generates return OTP."""
    return initiate_self_return(
        db,
        renter_id=auth_ctx.user.id,
        rental_id=rental_id,
        pass_token=payload.rental_pass_token,
        settings=settings,
    )


@rentals_router.post("/{rental_id}/return/verify", response_model=RentalOut)
def post_verify_return(
    rental_id: UUID,
    payload: RentalOtpVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RentalOut:
    """Owner verifies SELF return OTP -> RETURNED."""
    return verify_self_return(
        db,
        owner_id=auth_ctx.user.id,
        rental_id=rental_id,
        otp=payload.otp,
        pass_token=payload.rental_pass_token,
        settings=settings,
    )
