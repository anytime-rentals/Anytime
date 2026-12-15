import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    DeliveryEventType,
    DeliveryLegStatus,
    DeliveryLegType,
    DeliveryOtpPurpose,
    RentalEventType,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.models import DeliveryJob, DeliveryJobEvent, DeliveryJobOtp, Rental, RentalEvent
from app.modules.delivery.eligibility_service import assert_partner_eligible
from app.modules.delivery.job_service import _load_job_with_relations, serialize_job
from app.modules.rentals.security_utils import (
    generate_numeric_otp,
    hash_otp,
    verify_otp_hash,
)
from app.schemas import DeliveryJobOut, DeliveryOtpInitiateOut


def _issue_delivery_job_otp(
    db: Session,
    *,
    job: DeliveryJob,
    actor_id: UUID,
    purpose: DeliveryOtpPurpose,
    event_type: DeliveryEventType,
    settings: Settings,
) -> DeliveryOtpInitiateOut:
    now = datetime.now(UTC)
    latest = db.scalar(
        select(DeliveryJobOtp)
        .where(
            DeliveryJobOtp.job_id == job.id,
            DeliveryJobOtp.purpose == purpose.value,
            DeliveryJobOtp.verified_at.is_(None),
            DeliveryJobOtp.invalidated_at.is_(None),
        )
        .order_by(DeliveryJobOtp.created_at.desc())
    )
    if latest is not None:
        cooldown_until = ensure_utc(latest.created_at) + timedelta(
            seconds=settings.otp_resend_cooldown_seconds
        )
        if cooldown_until > now and latest.attempt_count == 0:
            raise AnytimeError(
                code="OTP_COOLDOWN_ACTIVE",
                message="Wait before requesting another verification OTP.",
                status_code=429,
            )
        latest.invalidated_at = now

    raw_otp = generate_numeric_otp(settings.otp_length)
    salt = secrets.token_hex(16)
    expires_at = now + timedelta(seconds=settings.otp_expiry_seconds)

    db.add(
        DeliveryJobOtp(
            job_id=job.id,
            purpose=purpose.value,
            otp_hash=hash_otp(
                rental_id=job.id,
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
    )
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=actor_id,
            event_type=event_type.value,
            from_status=job.status,
            to_status=job.status,
            metadata_json={"purpose": purpose.value, "expires_at": expires_at.isoformat()},
        )
    )
    db.commit()

    dev_otp = (
        raw_otp
        if settings.app_env in ("development", "test") and settings.expose_dev_otp
        else None
    )
    return DeliveryOtpInitiateOut(
        job_id=job.id,
        purpose=purpose,
        expires_at=expires_at,
        dev_otp=dev_otp,
    )


def _verify_delivery_job_otp_row(
    db: Session,
    *,
    job: DeliveryJob,
    partner_id: UUID,
    purpose: DeliveryOtpPurpose,
    candidate_otp: str,
    settings: Settings,
) -> datetime:
    now = datetime.now(UTC)
    otp_row = db.scalar(
        select(DeliveryJobOtp)
        .where(
            DeliveryJobOtp.job_id == job.id,
            DeliveryJobOtp.purpose == purpose.value,
            DeliveryJobOtp.invalidated_at.is_(None),
        )
        .order_by(DeliveryJobOtp.created_at.desc())
    )
    if otp_row is None:
        raise AnytimeError(
            code="OTP_NOT_FOUND",
            message=f"No {purpose.value.lower()} OTP has been issued for this job.",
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
            message="This OTP has expired.",
            status_code=400,
        )
    if otp_row.attempt_count >= otp_row.max_attempts:
        raise AnytimeError(
            code="OTP_ATTEMPTS_EXCEEDED",
            message="Maximum OTP attempts exceeded.",
            status_code=429,
        )
    if otp_row.cooldown_until is not None and ensure_utc(otp_row.cooldown_until) > now:
        raise AnytimeError(
            code="OTP_COOLDOWN_ACTIVE",
            message="Too many incorrect attempts; wait before retrying.",
            status_code=429,
        )

    is_valid = verify_otp_hash(
        rental_id=job.id,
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
                message="Maximum OTP attempts exceeded.",
                status_code=429,
            )
        if otp_row.attempt_count >= 3:
            otp_row.cooldown_until = now + timedelta(seconds=15)
        db.commit()
        raise AnytimeError(
            code="INVALID_OTP",
            message="Incorrect delivery verification OTP.",
            status_code=400,
            details={"attempts_remaining": otp_row.max_attempts - otp_row.attempt_count},
        )

    otp_row.verified_at = now
    otp_row.verified_by_user_id = partner_id
    return now


def initiate_collection_otp(
    db: Session,
    *,
    actor_id: UUID,
    job_id: UUID,
    settings: Settings,
) -> DeliveryOtpInitiateOut:
    """Authorized sender (Owner for PICKUP, Renter for RETURN) issues collection OTP."""
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Linked rental not found.",
            status_code=404,
        )
    expected_sender_id = (
        job.rental.owner_id
        if job.leg_type == DeliveryLegType.PICKUP.value
        else job.rental.renter_id
    )
    if actor_id != expected_sender_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the item sender for this leg can issue the collection OTP.",
            status_code=403,
        )
    if job.status != DeliveryLegStatus.PARTNER_TO_PICKUP.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "Collection OTP requires partner status PARTNER_TO_PICKUP "
                f"(current: {job.status})."
            ),
            status_code=409,
        )
    return _issue_delivery_job_otp(
        db,
        job=job,
        actor_id=actor_id,
        purpose=DeliveryOtpPurpose.COLLECTION,
        event_type=DeliveryEventType.COLLECTION_OTP_ISSUED,
        settings=settings,
    )


def verify_collection_otp(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
    otp: str,
    settings: Settings,
) -> DeliveryJobOut:
    """Assigned partner verifies collection OTP -> transitions job to ITEM_COLLECTED."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can verify collection.",
            status_code=403,
        )
    if job.status != DeliveryLegStatus.PARTNER_TO_PICKUP.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "Collection verification requires PARTNER_TO_PICKUP status "
                f"(current: {job.status})."
            ),
            status_code=409,
        )

    now = _verify_delivery_job_otp_row(
        db,
        job=job,
        partner_id=partner_id,
        purpose=DeliveryOtpPurpose.COLLECTION,
        candidate_otp=otp,
        settings=settings,
    )
    job.status = DeliveryLegStatus.ITEM_COLLECTED.value
    job.collected_at = now
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.COLLECTION_VERIFIED.value,
            from_status=DeliveryLegStatus.PARTNER_TO_PICKUP.value,
            to_status=DeliveryLegStatus.ITEM_COLLECTED.value,
            metadata_json={"collected_at": now.isoformat()},
        )
    )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def initiate_delivery_otp(
    db: Session,
    *,
    actor_id: UUID,
    job_id: UUID,
    settings: Settings,
) -> DeliveryOtpInitiateOut:
    """Authorized recipient (Renter for PICKUP, Owner for RETURN) issues delivery OTP."""
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Linked rental not found.",
            status_code=404,
        )
    expected_recipient_id = (
        job.rental.renter_id
        if job.leg_type == DeliveryLegType.PICKUP.value
        else job.rental.owner_id
    )
    if actor_id != expected_recipient_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the leg recipient can issue the delivery OTP.",
            status_code=403,
        )
    if job.status not in (
        DeliveryLegStatus.ITEM_COLLECTED.value,
        DeliveryLegStatus.IN_TRANSIT.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "Delivery OTP requires ITEM_COLLECTED or IN_TRANSIT status "
                f"(current: {job.status})."
            ),
            status_code=409,
        )
    return _issue_delivery_job_otp(
        db,
        job=job,
        actor_id=actor_id,
        purpose=DeliveryOtpPurpose.DELIVERY,
        event_type=DeliveryEventType.DELIVERY_OTP_ISSUED,
        settings=settings,
    )


def verify_delivery_otp(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
    otp: str,
    settings: Settings,
) -> DeliveryJobOut:
    """Assigned partner verifies delivery OTP and advances linked Rental lifecycle."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can verify delivery completion.",
            status_code=403,
        )
    if job.status != DeliveryLegStatus.IN_TRANSIT.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "Delivery completion requires IN_TRANSIT status "
                f"(current: {job.status})."
            ),
            status_code=409,
        )

    rental = db.scalar(
        select(Rental).where(Rental.id == job.rental_id).with_for_update()
    )
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Linked rental was not found.",
            status_code=404,
        )

    now = _verify_delivery_job_otp_row(
        db,
        job=job,
        partner_id=partner_id,
        purpose=DeliveryOtpPurpose.DELIVERY,
        candidate_otp=otp,
        settings=settings,
    )

    if job.leg_type == DeliveryLegType.PICKUP.value:
        if rental.status not in (
            RentalStatus.CONFIRMED.value,
            RentalStatus.PICKUP_PENDING.value,
        ):
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=f"Rental status ({rental.status}) cannot complete pickup delivery.",
                status_code=409,
            )
        next_job_status = DeliveryLegStatus.DELIVERED.value
        prev_rental_status = rental.status
        rental.status = RentalStatus.ACTIVE.value
        rental.pickup_verified_at = now
        rental_event_type = RentalEventType.PICKUP_VERIFIED.value
    else:
        if rental.status not in (
            RentalStatus.ACTIVE.value,
            RentalStatus.RETURN_PENDING.value,
        ):
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=f"Rental status ({rental.status}) cannot complete return delivery.",
                status_code=409,
            )
        next_job_status = DeliveryLegStatus.RETURNED_TO_ORIGIN.value
        prev_rental_status = rental.status
        rental.status = RentalStatus.RETURNED.value
        rental.return_verified_at = now
        rental_event_type = RentalEventType.RETURN_VERIFIED.value

    job.status = next_job_status
    job.completed_at = now
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.DELIVERY_VERIFIED.value,
            from_status=DeliveryLegStatus.IN_TRANSIT.value,
            to_status=next_job_status,
            metadata_json={"completed_at": now.isoformat()},
        )
    )
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=partner_id,
            event_type=rental_event_type,
            from_status=prev_rental_status,
            to_status=rental.status,
            metadata_json={
                "fulfillment_mode": "DELIVERY",
                "delivery_job_code": job.job_code,
            },
        )
    )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )
