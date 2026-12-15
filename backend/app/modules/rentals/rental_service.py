import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    AvailabilityBlockReason,
    FulfillmentMode,
    HandoverVerificationStatus,
    RentalEventType,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.core.security import hash_token
from app.models import (
    HandoverVerification,
    Item,
    ItemAvailabilityBlock,
    NegotiationOffer,
    Rental,
    RentalEvent,
    RentalNegotiation,
    RentalPass,
    User,
)
from app.modules.rentals.security_utils import (
    derive_rental_pass_token,
    generate_rental_code,
)
from app.schemas import (
    RentalEventOut,
    RentalOut,
    RentalPassSummaryOut,
    RentalPassTokenOut,
    RentalPassVerifyOut,
)


def serialize_rental(rental: Rental) -> RentalOut:
    """Serialize Rental ORM object with immutable snapshot, pass summary, and events."""
    now = datetime.now(UTC)
    pass_summary: RentalPassSummaryOut | None = None
    if rental.rental_pass is not None:
        rp = rental.rental_pass
        pass_summary = RentalPassSummaryOut(
            is_active=rp.revoked_at is None and ensure_utc(rp.expires_at) > now,
            expires_at=ensure_utc(rp.expires_at),
            revoked_at=ensure_utc(rp.revoked_at) if rp.revoked_at else None,
            last_verified_at=(
                ensure_utc(rp.last_verified_at) if rp.last_verified_at else None
            ),
        )

    owner_name = (
        rental.owner.profile.full_name
        if rental.owner and rental.owner.profile
        else "Owner"
    )
    renter_name = (
        rental.renter.profile.full_name
        if rental.renter and rental.renter.profile
        else "Renter"
    )

    return RentalOut(
        id=rental.id,
        rental_code=rental.rental_code,
        negotiation_id=rental.negotiation_id,
        item_id=rental.item_id,
        owner_id=rental.owner_id,
        owner_name=owner_name,
        renter_id=rental.renter_id,
        renter_name=renter_name,
        item_title_snapshot=rental.item_title_snapshot,
        item_category_snapshot=rental.item_category_snapshot,
        currency=rental.currency,
        start_at=ensure_utc(rental.start_at),
        end_at=ensure_utc(rental.end_at),
        agreed_daily_rate_paise=rental.agreed_daily_rate_paise,
        agreed_total_rental_paise=rental.agreed_total_rental_paise,
        agreed_deposit_paise=rental.agreed_deposit_paise,
        agreed_terms_note=rental.agreed_terms_note,
        pickup_mode=FulfillmentMode(rental.pickup_mode),
        return_mode=FulfillmentMode(rental.return_mode),
        agreed_pickup_delivery_fee_paise=rental.agreed_pickup_delivery_fee_paise,
        agreed_return_delivery_fee_paise=rental.agreed_return_delivery_fee_paise,
        status=RentalStatus(rental.status),
        confirmed_at=ensure_utc(rental.confirmed_at),
        pickup_verified_at=(
            ensure_utc(rental.pickup_verified_at) if rental.pickup_verified_at else None
        ),
        return_verified_at=(
            ensure_utc(rental.return_verified_at) if rental.return_verified_at else None
        ),
        cancelled_at=ensure_utc(rental.cancelled_at) if rental.cancelled_at else None,
        cancellation_reason=rental.cancellation_reason,
        rental_pass_summary=pass_summary,
        events=[
            RentalEventOut(
                id=ev.id,
                rental_id=ev.rental_id,
                actor_id=ev.actor_id,
                event_type=RentalEventType(ev.event_type),
                from_status=RentalStatus(ev.from_status) if ev.from_status else None,
                to_status=RentalStatus(ev.to_status) if ev.to_status else None,
                metadata=dict(ev.metadata_json or {}),
                created_at=ensure_utc(ev.created_at),
            )
            for ev in rental.events
        ],
    )


def load_rental_for_participant(
    db: Session,
    *,
    rental_id: UUID,
    user_id: UUID,
    for_update: bool = False,
) -> Rental:
    """Load Rental with relations and enforce participant authorization."""
    stmt = (
        select(Rental)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Rental.owner).selectinload(User.profile),
            selectinload(Rental.renter).selectinload(User.profile),
            selectinload(Rental.rental_pass),
            selectinload(Rental.events),
        )
        .where(Rental.id == rental_id)
    )
    if for_update:
        stmt = stmt.with_for_update()

    rental = db.scalar(stmt)
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Rental was not found.",
            status_code=404,
        )
    if user_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not a participant of this rental.",
            status_code=403,
        )
    return rental


def create_confirmed_rental_in_tx(
    db: Session,
    *,
    negotiation: RentalNegotiation,
    offer: NegotiationOffer,
    item: Item,
    actor_id: UUID,
    settings: Settings,
) -> tuple[Rental, str]:
    """Create Rental, RentalPass, CONFIRMED_RENTAL block, and events in caller's transaction."""
    now = datetime.now(UTC)

    rental_code = generate_rental_code()
    while db.scalar(select(Rental.id).where(Rental.rental_code == rental_code)) is not None:
        rental_code = generate_rental_code()

    rental = Rental(
        rental_code=rental_code,
        negotiation_id=negotiation.id,
        accepted_offer_id=offer.id,
        item_id=item.id,
        owner_id=negotiation.owner_id,
        renter_id=negotiation.renter_id,
        item_title_snapshot=item.title,
        item_category_snapshot=item.category,
        currency=item.currency,
        start_at=ensure_utc(offer.start_at),
        end_at=ensure_utc(offer.end_at),
        agreed_daily_rate_paise=offer.daily_rate_paise,
        agreed_total_rental_paise=offer.total_rental_paise,
        agreed_deposit_paise=offer.security_deposit_paise,
        agreed_terms_note=offer.terms_note,
        pickup_mode=offer.pickup_mode,
        return_mode=offer.return_mode,
        agreed_pickup_delivery_fee_paise=offer.pickup_delivery_fee_paise,
        agreed_return_delivery_fee_paise=offer.return_delivery_fee_paise,
        delivery_address_snapshot=offer.delivery_address,
        delivery_latitude=offer.delivery_latitude,
        delivery_longitude=offer.delivery_longitude,
        status=RentalStatus.CONFIRMED.value,
        confirmed_at=now,
    )
    db.add(rental)
    db.flush()

    from app.modules.delivery.job_service import create_delivery_jobs_for_rental_in_tx

    create_delivery_jobs_for_rental_in_tx(
        db,
        rental=rental,
        item=item,
        actor_id=actor_id,
    )

    pass_nonce = secrets.token_urlsafe(24)
    pass_token = derive_rental_pass_token(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        pass_nonce=pass_nonce,
        secret_key=settings.jwt_secret_key,
    )
    pass_expires_at = ensure_utc(offer.end_at) + timedelta(days=7)
    db.add(
        RentalPass(
            rental_id=rental.id,
            pass_token_hash=hash_token(pass_token),
            pass_nonce=pass_nonce,
            expires_at=pass_expires_at,
        )
    )

    db.add(
        ItemAvailabilityBlock(
            item_id=item.id,
            rental_id=rental.id,
            starts_at=ensure_utc(offer.start_at),
            ends_at=ensure_utc(offer.end_at),
            reason=AvailabilityBlockReason.CONFIRMED_RENTAL.value,
            notes=f"Confirmed rental {rental.rental_code}",
        )
    )

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=RentalEventType.RENTAL_CONFIRMED.value,
            from_status=None,
            to_status=RentalStatus.CONFIRMED.value,
            metadata_json={
                "rental_code": rental.rental_code,
                "pickup_mode": rental.pickup_mode,
                "return_mode": rental.return_mode,
            },
        )
    )
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=RentalEventType.PASS_ISSUED.value,
            from_status=RentalStatus.CONFIRMED.value,
            to_status=RentalStatus.CONFIRMED.value,
            metadata_json={"expires_at": pass_expires_at.isoformat()},
        )
    )
    db.flush()
    return rental, pass_token


def list_rentals_for_user(
    db: Session,
    *,
    user_id: UUID,
    role_filter: str | None = None,
    status_filter: RentalStatus | None = None,
) -> list[RentalOut]:
    """List rentals where the user is owner and/or renter."""
    stmt = select(Rental).options(
        selectinload(Rental.owner).selectinload(User.profile),
        selectinload(Rental.renter).selectinload(User.profile),
        selectinload(Rental.rental_pass),
        selectinload(Rental.events),
    )

    if role_filter == "owner":
        stmt = stmt.where(Rental.owner_id == user_id)
    elif role_filter == "renter":
        stmt = stmt.where(Rental.renter_id == user_id)
    else:
        stmt = stmt.where((Rental.owner_id == user_id) | (Rental.renter_id == user_id))

    if status_filter is not None:
        stmt = stmt.where(Rental.status == status_filter.value)

    stmt = stmt.order_by(Rental.created_at.desc())
    rentals = list(db.scalars(stmt).all())
    return [serialize_rental(r) for r in rentals]


def get_rental_detail(db: Session, *, user_id: UUID, rental_id: UUID) -> RentalOut:
    """Retrieve confirmed rental detail for authorized participant."""
    rental = load_rental_for_participant(db, rental_id=rental_id, user_id=user_id)
    return serialize_rental(rental)


def _assert_active_pass(
    rental: Rental,
    *,
    pass_token: str | None = None,
) -> RentalPass:
    now = datetime.now(UTC)
    rp = rental.rental_pass
    if rp is None:
        raise AnytimeError(
            code="PASS_NOT_FOUND",
            message="Rental Pass does not exist for this rental.",
            status_code=404,
        )
    if rp.revoked_at is not None:
        raise AnytimeError(
            code="PASS_REVOKED",
            message="Rental Pass has been revoked.",
            status_code=401,
        )
    if ensure_utc(rp.expires_at) <= now:
        raise AnytimeError(
            code="PASS_EXPIRED",
            message="Rental Pass has expired.",
            status_code=401,
        )
    if pass_token is not None:
        if not hmac.compare_digest(hash_token(pass_token), rp.pass_token_hash):
            raise AnytimeError(
                code="INVALID_RENTAL_PASS",
                message="Provided Rental Pass token is invalid.",
                status_code=401,
            )
        rp.last_verified_at = now
    return rp


def get_participant_rental_pass(
    db: Session,
    *,
    user_id: UUID,
    rental_id: UUID,
    settings: Settings,
) -> RentalPassTokenOut:
    """Return active Rental Pass token exclusively to authorized owner or renter."""
    rental = load_rental_for_participant(db, rental_id=rental_id, user_id=user_id)
    rp = _assert_active_pass(rental)
    token = derive_rental_pass_token(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        pass_nonce=rp.pass_nonce,
        secret_key=settings.jwt_secret_key,
    )
    return RentalPassTokenOut(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        rental_pass_token=token,
        status=RentalStatus(rental.status),
        expires_at=ensure_utc(rp.expires_at),
        revoked_at=ensure_utc(rp.revoked_at) if rp.revoked_at else None,
    )


def verify_participant_rental_pass(
    db: Session,
    *,
    user_id: UUID,
    rental_id: UUID,
    pass_token: str,
) -> RentalPassVerifyOut:
    """Verify a presented Rental Pass token and record verification audit event."""
    rental = load_rental_for_participant(db, rental_id=rental_id, user_id=user_id)
    rp = _assert_active_pass(rental, pass_token=pass_token)
    now = datetime.now(UTC)
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=user_id,
            event_type=RentalEventType.PASS_VERIFIED.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={"verified_at": now.isoformat()},
        )
    )
    db.commit()
    return RentalPassVerifyOut(
        valid=True,
        rental_id=rental.id,
        rental_code=rental.rental_code,
        status=RentalStatus(rental.status),
        verified_at=ensure_utc(rp.last_verified_at or now),
    )


def revoke_rental_pass(
    db: Session,
    *,
    user_id: UUID,
    rental_id: UUID,
    reason: str | None,
) -> RentalOut:
    """Revoke current Rental Pass for a rental (owner or renter)."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=user_id, for_update=True
    )
    rp = rental.rental_pass
    if rp is None:
        raise AnytimeError(
            code="PASS_NOT_FOUND",
            message="Rental Pass not found.",
            status_code=404,
        )
    if rp.revoked_at is None:
        rp.revoked_at = datetime.now(UTC)
        rp.revoked_reason = reason or "REVOKED_BY_PARTICIPANT"
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=user_id,
                event_type=RentalEventType.PASS_REVOKED.value,
                from_status=rental.status,
                to_status=rental.status,
                metadata_json={"reason": rp.revoked_reason},
            )
        )
        db.commit()
    return serialize_rental(load_rental_for_participant(db, rental_id=rental.id, user_id=user_id))


def rotate_rental_pass(
    db: Session,
    *,
    user_id: UUID,
    rental_id: UUID,
    settings: Settings,
) -> RentalPassTokenOut:
    """Rotate Rental Pass token (invalidates prior token) for non-cancelled rentals."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=user_id, for_update=True
    )
    if rental.status in (RentalStatus.CANCELLED.value, RentalStatus.RETURNED.value):
        raise AnytimeError(
            code="INVALID_STATE",
            message="Cannot rotate Rental Pass for a closed or cancelled rental.",
            status_code=409,
        )
    rp = rental.rental_pass
    if rp is None:
        raise AnytimeError(
            code="PASS_NOT_FOUND",
            message="Rental Pass not found.",
            status_code=404,
        )

    new_nonce = secrets.token_urlsafe(24)
    new_token = derive_rental_pass_token(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        pass_nonce=new_nonce,
        secret_key=settings.jwt_secret_key,
    )
    rp.pass_nonce = new_nonce
    rp.pass_token_hash = hash_token(new_token)
    rp.revoked_at = None
    rp.revoked_reason = None
    rp.expires_at = ensure_utc(rental.end_at) + timedelta(days=7)

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=user_id,
            event_type=RentalEventType.PASS_ROTATED.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={"expires_at": rp.expires_at.isoformat()},
        )
    )
    db.commit()
    return RentalPassTokenOut(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        rental_pass_token=new_token,
        status=RentalStatus(rental.status),
        expires_at=ensure_utc(rp.expires_at),
        revoked_at=None,
    )


def cancel_rental(
    db: Session,
    *,
    user_id: UUID,
    rental_id: UUID,
    reason: str | None,
) -> RentalOut:
    """Cancel an unfulfilled rental, release its availability block, and revoke pass/OTPs."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=user_id, for_update=True
    )
    if rental.status not in (
        RentalStatus.CONFIRMED.value,
        RentalStatus.PICKUP_PENDING.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Rental in status {rental.status} cannot be cancelled.",
            status_code=409,
        )

    now = datetime.now(UTC)
    prev_status = rental.status
    rental.status = RentalStatus.CANCELLED.value
    rental.cancelled_at = now
    rental.cancelled_by_user_id = user_id
    rental.cancellation_reason = reason

    # Release linked CONFIRMED_RENTAL availability block atomically.
    db.execute(
        delete(ItemAvailabilityBlock).where(ItemAvailabilityBlock.rental_id == rental.id)
    )

    from app.modules.delivery.job_service import (
        cancel_uncollected_jobs_for_rental_in_tx,
    )

    cancel_uncollected_jobs_for_rental_in_tx(
        db,
        rental_id=rental.id,
        actor_id=user_id,
        reason=reason,
    )

    if rental.rental_pass is not None and rental.rental_pass.revoked_at is None:
        rental.rental_pass.revoked_at = now
        rental.rental_pass.revoked_reason = "RENTAL_CANCELLED"
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=user_id,
                event_type=RentalEventType.PASS_REVOKED.value,
                from_status=prev_status,
                to_status=RentalStatus.CANCELLED.value,
                metadata_json={"reason": "RENTAL_CANCELLED"},
            )
        )

    pending_handovers = list(
        db.scalars(
            select(HandoverVerification).where(
                HandoverVerification.rental_id == rental.id,
                HandoverVerification.status == HandoverVerificationStatus.PENDING.value,
            )
        ).all()
    )
    for handover in pending_handovers:
        handover.status = HandoverVerificationStatus.CANCELLED.value
        handover.invalidated_at = now

    from app.modules.evidence_disputes.evidence_service import (
        cancel_checkpoints_for_rental,
    )

    cancel_checkpoints_for_rental(db, rental=rental)

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=user_id,
            event_type=RentalEventType.RENTAL_CANCELLED.value,
            from_status=prev_status,
            to_status=RentalStatus.CANCELLED.value,
            metadata_json={"reason": reason or ""},
        )
    )
    db.commit()
    return serialize_rental(load_rental_for_participant(db, rental_id=rental.id, user_id=user_id))
