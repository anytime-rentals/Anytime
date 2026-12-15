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
    RentalEventType,
    RentalOtpPurpose,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.core.security import hash_token
from app.models import (
    Item,
    ItemAvailabilityBlock,
    NegotiationOffer,
    Rental,
    RentalEvent,
    RentalNegotiation,
    RentalOtp,
    RentalPass,
    User,
)
from app.modules.rentals.security_utils import (
    derive_rental_pass_token,
    generate_numeric_otp,
    generate_rental_code,
    hash_otp,
    verify_otp_hash,
)
from app.schemas import (
    RentalEventOut,
    RentalOtpInitiateResponse,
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

    active_otps = list(
        db.scalars(
            select(RentalOtp).where(
                RentalOtp.rental_id == rental.id,
                RentalOtp.verified_at.is_(None),
                RentalOtp.invalidated_at.is_(None),
            )
        ).all()
    )
    for otp_row in active_otps:
        otp_row.invalidated_at = now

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


def _issue_rental_otp(
    db: Session,
    *,
    rental: Rental,
    actor_id: UUID,
    purpose: RentalOtpPurpose,
    pass_token: str,
    next_status: RentalStatus,
    event_type: RentalEventType,
    settings: Settings,
) -> RentalOtpInitiateResponse:
    """Shared OTP issuance flow for SELF pickup and SELF return."""
    _assert_active_pass(rental, pass_token=pass_token)
    now = datetime.now(UTC)

    latest_unverified = db.scalar(
        select(RentalOtp)
        .where(
            RentalOtp.rental_id == rental.id,
            RentalOtp.purpose == purpose.value,
            RentalOtp.verified_at.is_(None),
            RentalOtp.invalidated_at.is_(None),
        )
        .order_by(RentalOtp.created_at.desc())
    )
    if latest_unverified is not None:
        cooldown_until = ensure_utc(latest_unverified.created_at) + timedelta(
            seconds=settings.otp_resend_cooldown_seconds
        )
        if cooldown_until > now and latest_unverified.attempt_count == 0:
            raise AnytimeError(
                code="OTP_COOLDOWN_ACTIVE",
                message="Please wait before requesting another OTP.",
                status_code=429,
            )
        latest_unverified.invalidated_at = now

    raw_otp = generate_numeric_otp(settings.otp_length)
    salt = secrets.token_hex(16)
    expires_at = now + timedelta(seconds=settings.otp_expiry_seconds)

    otp_row = RentalOtp(
        rental_id=rental.id,
        purpose=purpose.value,
        otp_hash=hash_otp(
            rental_id=rental.id,
            purpose=purpose.value,
            salt=salt,
            otp=raw_otp,
            secret_key=settings.jwt_secret_key,
        ),
        otp_salt=salt,
        issued_by_user_id=actor_id,
        expires_at=expires_at,
        max_attempts=settings.otp_max_attempts,
    )
    db.add(otp_row)

    prev_status = rental.status
    rental.status = next_status.value
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=event_type.value,
            from_status=prev_status,
            to_status=next_status.value,
            metadata_json={"purpose": purpose.value, "expires_at": expires_at.isoformat()},
        )
    )
    db.commit()

    refreshed = load_rental_for_participant(db, rental_id=rental.id, user_id=actor_id)
    dev_otp = (
        raw_otp
        if settings.app_env in ("development", "test") and settings.expose_dev_otp
        else None
    )
    return RentalOtpInitiateResponse(
        rental=serialize_rental(refreshed),
        purpose=purpose,
        expires_at=expires_at,
        dev_otp=dev_otp,
    )


def _verify_rental_otp(
    db: Session,
    *,
    rental: Rental,
    actor_id: UUID,
    purpose: RentalOtpPurpose,
    candidate_otp: str,
    pass_token: str,
    next_status: RentalStatus,
    event_type: RentalEventType,
    settings: Settings,
) -> RentalOut:
    """Shared OTP verification flow enforcing expiry, attempt limits, and no reuse."""
    _assert_active_pass(rental, pass_token=pass_token)
    now = datetime.now(UTC)

    otp_row = db.scalar(
        select(RentalOtp)
        .where(
            RentalOtp.rental_id == rental.id,
            RentalOtp.purpose == purpose.value,
            RentalOtp.invalidated_at.is_(None),
        )
        .order_by(RentalOtp.created_at.desc())
    )
    if otp_row is None:
        raise AnytimeError(
            code="OTP_NOT_FOUND",
            message=f"No {purpose.value.lower()} OTP has been issued for this rental.",
            status_code=400,
        )
    if otp_row.verified_at is not None:
        raise AnytimeError(
            code="OTP_ALREADY_USED",
            message="This OTP has already been verified and cannot be reused.",
            status_code=400,
        )
    if ensure_utc(otp_row.expires_at) <= now:
        raise AnytimeError(
            code="OTP_EXPIRED",
            message="This OTP has expired. Request a new OTP.",
            status_code=400,
        )
    if otp_row.attempt_count >= otp_row.max_attempts:
        raise AnytimeError(
            code="OTP_ATTEMPTS_EXCEEDED",
            message="Maximum OTP verification attempts exceeded. Issue a new OTP.",
            status_code=429,
        )
    if otp_row.cooldown_until is not None and ensure_utc(otp_row.cooldown_until) > now:
        raise AnytimeError(
            code="OTP_COOLDOWN_ACTIVE",
            message="Too many incorrect attempts. Wait before retrying.",
            status_code=429,
        )

    is_valid = verify_otp_hash(
        rental_id=rental.id,
        purpose=purpose.value,
        salt=otp_row.otp_salt,
        candidate_otp=candidate_otp,
        expected_hash=otp_row.otp_hash,
        secret_key=settings.jwt_secret_key,
    )
    if not is_valid:
        otp_row.attempt_count += 1
        otp_row.last_attempt_at = now
        if otp_row.attempt_count >= otp_row.max_attempts:
            db.commit()
            raise AnytimeError(
                code="OTP_ATTEMPTS_EXCEEDED",
                message="Maximum OTP verification attempts exceeded. Issue a new OTP.",
                status_code=429,
            )
        if otp_row.attempt_count >= 3:
            otp_row.cooldown_until = now + timedelta(seconds=15)
        db.commit()
        raise AnytimeError(
            code="INVALID_OTP",
            message="Incorrect OTP code.",
            status_code=400,
            details={"attempts_remaining": otp_row.max_attempts - otp_row.attempt_count},
        )

    otp_row.verified_at = now
    otp_row.verified_by_user_id = actor_id
    prev_status = rental.status
    rental.status = next_status.value
    if purpose == RentalOtpPurpose.PICKUP:
        rental.pickup_verified_at = now
    else:
        rental.return_verified_at = now

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=event_type.value,
            from_status=prev_status,
            to_status=next_status.value,
            metadata_json={"purpose": purpose.value, "verified_at": now.isoformat()},
        )
    )
    db.commit()
    return serialize_rental(
        load_rental_for_participant(db, rental_id=rental.id, user_id=actor_id)
    )


def initiate_self_pickup(
    db: Session,
    *,
    owner_id: UUID,
    rental_id: UUID,
    pass_token: str,
    settings: Settings,
) -> RentalOtpInitiateResponse:
    """Owner initiates SELF pickup handover and generates a pickup OTP."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=owner_id, for_update=True
    )
    if rental.owner_id != owner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the item owner can initiate pickup verification.",
            status_code=403,
        )
    if rental.pickup_mode != FulfillmentMode.SELF.value:
        raise AnytimeError(
            code="FULFILLMENT_MODE_MISMATCH",
            message="Pickup mode is DELIVERY; partner delivery legs are handled in M4.",
            status_code=409,
        )
    if rental.status not in (
        RentalStatus.CONFIRMED.value,
        RentalStatus.PICKUP_PENDING.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot initiate pickup when rental status is {rental.status}.",
            status_code=409,
        )

    return _issue_rental_otp(
        db,
        rental=rental,
        actor_id=owner_id,
        purpose=RentalOtpPurpose.PICKUP,
        pass_token=pass_token,
        next_status=RentalStatus.PICKUP_PENDING,
        event_type=RentalEventType.PICKUP_INITIATED,
        settings=settings,
    )


def verify_self_pickup(
    db: Session,
    *,
    renter_id: UUID,
    rental_id: UUID,
    otp: str,
    pass_token: str,
    settings: Settings,
) -> RentalOut:
    """Renter completes SELF pickup OTP verification -> transitions rental to ACTIVE."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=renter_id, for_update=True
    )
    if rental.renter_id != renter_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the renter can complete pickup OTP verification.",
            status_code=403,
        )
    if rental.pickup_mode != FulfillmentMode.SELF.value:
        raise AnytimeError(
            code="FULFILLMENT_MODE_MISMATCH",
            message="Pickup mode is DELIVERY; partner delivery legs are handled in M4.",
            status_code=409,
        )
    if rental.status != RentalStatus.PICKUP_PENDING.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                f"Pickup verification requires PICKUP_PENDING status (current: {rental.status})."
            ),
            status_code=409,
        )

    return _verify_rental_otp(
        db,
        rental=rental,
        actor_id=renter_id,
        purpose=RentalOtpPurpose.PICKUP,
        candidate_otp=otp,
        pass_token=pass_token,
        next_status=RentalStatus.ACTIVE,
        event_type=RentalEventType.PICKUP_VERIFIED,
        settings=settings,
    )


def initiate_self_return(
    db: Session,
    *,
    renter_id: UUID,
    rental_id: UUID,
    pass_token: str,
    settings: Settings,
) -> RentalOtpInitiateResponse:
    """Renter initiates SELF return and generates a return OTP."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=renter_id, for_update=True
    )
    if rental.renter_id != renter_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the renter can initiate self-return.",
            status_code=403,
        )
    if rental.return_mode != FulfillmentMode.SELF.value:
        raise AnytimeError(
            code="FULFILLMENT_MODE_MISMATCH",
            message="Return mode is DELIVERY; partner return legs are handled in M4.",
            status_code=409,
        )
    if rental.status not in (
        RentalStatus.ACTIVE.value,
        RentalStatus.RETURN_PENDING.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot initiate return when rental status is {rental.status}.",
            status_code=409,
        )

    return _issue_rental_otp(
        db,
        rental=rental,
        actor_id=renter_id,
        purpose=RentalOtpPurpose.RETURN,
        pass_token=pass_token,
        next_status=RentalStatus.RETURN_PENDING,
        event_type=RentalEventType.RETURN_INITIATED,
        settings=settings,
    )


def verify_self_return(
    db: Session,
    *,
    owner_id: UUID,
    rental_id: UUID,
    otp: str,
    pass_token: str,
    settings: Settings,
) -> RentalOut:
    """Owner verifies SELF return OTP -> transitions rental to RETURNED."""
    rental = load_rental_for_participant(
        db, rental_id=rental_id, user_id=owner_id, for_update=True
    )
    if rental.owner_id != owner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the item owner can complete return OTP verification.",
            status_code=403,
        )
    if rental.return_mode != FulfillmentMode.SELF.value:
        raise AnytimeError(
            code="FULFILLMENT_MODE_MISMATCH",
            message="Return mode is DELIVERY; partner return legs are handled in M4.",
            status_code=409,
        )
    if rental.status != RentalStatus.RETURN_PENDING.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                f"Return verification requires RETURN_PENDING status (current: {rental.status})."
            ),
            status_code=409,
        )

    return _verify_rental_otp(
        db,
        rental=rental,
        actor_id=owner_id,
        purpose=RentalOtpPurpose.RETURN,
        candidate_otp=otp,
        pass_token=pass_token,
        next_status=RentalStatus.RETURNED,
        event_type=RentalEventType.RETURN_VERIFIED,
        settings=settings,
    )
