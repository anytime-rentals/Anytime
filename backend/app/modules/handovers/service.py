import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    ConditionStage,
    DeliveryEventType,
    DeliveryLegStatus,
    DeliveryLegType,
    EvidencePartyRole,
    FulfillmentMode,
    HandoverType,
    HandoverVerificationStatus,
    NotificationCategory,
    RentalEventType,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.core.security import hash_token
from app.models import (
    DeliveryJob,
    DeliveryJobEvent,
    HandoverVerification,
    Rental,
    RentalEvent,
    User,
)
from app.modules.delivery.eligibility_service import assert_partner_eligible
from app.modules.delivery.job_service import _load_job_with_relations, serialize_job
from app.modules.notifications.service import create_notification
from app.modules.rentals.rental_service import (
    load_rental_for_participant,
    serialize_rental,
)
from app.modules.rentals.security_utils import (
    derive_rental_pass_token,
    generate_six_digit_code,
    hash_verification_code,
    verify_code_hash,
)
from app.schemas import (
    HandoverCodeGenerateOut,
    HandoverCodeGenerateRequest,
    HandoverCodeVerifyRequest,
    HandoverVerificationOut,
    HandoverVerifyOut,
)


def _assert_rental_pass_valid(
    rental: Rental,
    *,
    pass_token: str | None,
) -> None:
    rp = rental.rental_pass
    now = datetime.now(UTC)
    if rp is None:
        raise AnytimeError(
            code="RENTAL_PASS_NOT_FOUND",
            message="Rental Pass is missing for this rental.",
            status_code=404,
        )
    if rp.revoked_at is not None:
        raise AnytimeError(
            code="RENTAL_PASS_REVOKED",
            message="Rental Pass has been revoked and cannot be used for handover.",
            status_code=400,
        )
    if ensure_utc(rp.expires_at) <= now:
        raise AnytimeError(
            code="RENTAL_PASS_EXPIRED",
            message="Rental Pass has expired.",
            status_code=400,
        )
    if pass_token is not None and rp.pass_token_hash != hash_token(pass_token):
        raise AnytimeError(
            code="INVALID_RENTAL_PASS",
            message="Presented Rental Pass token does not match this rental.",
            status_code=403,
        )


def _derive_rental_pass_if_unused(rental: Rental, *, settings: Settings) -> str:
    """Keep compatibility helper import clean."""
    return derive_rental_pass_token(
        rental_id=rental.id,
        rental_code=rental.rental_code,
        pass_nonce=rental.rental_pass.pass_nonce if rental.rental_pass else "",
        secret_key=settings.jwt_secret_key,
    )


def _viewer_role_for_record(
    record: HandoverVerification,
    *,
    viewer_user_id: UUID,
    is_admin: bool,
) -> Literal["GIVER", "RECEIVER", "PARTICIPANT", "ADMIN"]:
    if is_admin:
        return "ADMIN"
    if viewer_user_id == record.receiver_user_id:
        return "RECEIVER"
    if viewer_user_id == record.giver_user_id:
        return "GIVER"
    return "PARTICIPANT"


def serialize_handover(
    record: HandoverVerification,
    *,
    rental_code: str,
    job_code: str | None,
    viewer_user_id: UUID,
    is_admin: bool = False,
) -> HandoverVerificationOut:
    """Serialize non-secret HandoverVerification metadata (never returns plaintext code)."""
    return HandoverVerificationOut(
        id=record.id,
        rental_id=record.rental_id,
        rental_code=rental_code,
        delivery_job_id=record.delivery_job_id,
        job_code=job_code,
        handover_type=HandoverType(record.handover_type),
        giver_user_id=record.giver_user_id,
        receiver_user_id=record.receiver_user_id,
        status=HandoverVerificationStatus(record.status),
        expires_at=ensure_utc(record.expires_at),
        attempt_count=record.attempt_count,
        max_attempts=record.max_attempts,
        verified_at=ensure_utc(record.verified_at) if record.verified_at else None,
        created_at=ensure_utc(record.created_at),
        viewer_role=_viewer_role_for_record(
            record, viewer_user_id=viewer_user_id, is_admin=is_admin
        ),
    )


def _expire_stale_records(db: Session, records: list[HandoverVerification]) -> bool:
    now = datetime.now(UTC)
    changed = False
    for rec in records:
        if (
            rec.status == HandoverVerificationStatus.PENDING.value
            and ensure_utc(rec.expires_at) <= now
        ):
            rec.status = HandoverVerificationStatus.EXPIRED.value
            rec.invalidated_at = now
            changed = True
    return changed


def _resolve_handover_parties(
    db: Session,
    *,
    rental_id: UUID,
    delivery_job_id: UUID | None,
    handover_type: HandoverType,
    pass_token: str | None,
    for_action: Literal["GENERATE", "VERIFY"],
) -> tuple[Rental, DeliveryJob | None, UUID, UUID]:
    """Resolve authoritative giver (verifier) & receiver (code recipient) from DB."""
    stmt = (
        select(Rental)
        .options(
            selectinload(Rental.rental_pass),
            selectinload(Rental.owner).selectinload(User.profile),
            selectinload(Rental.renter).selectinload(User.profile),
            selectinload(Rental.events),
        )
        .where(Rental.id == rental_id)
        .with_for_update()
    )
    rental = db.scalar(stmt)
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Rental was not found.",
            status_code=404,
        )

    if handover_type in (HandoverType.SELF_PICKUP, HandoverType.SELF_RETURN):
        if delivery_job_id is not None:
            raise AnytimeError(
                code="VALIDATION_ERROR",
                message="delivery_job_id must not be set for SELF handover scenarios.",
                status_code=400,
            )
        _assert_rental_pass_valid(rental, pass_token=pass_token)

        if handover_type == HandoverType.SELF_PICKUP:
            if rental.pickup_mode != FulfillmentMode.SELF.value:
                raise AnytimeError(
                    code="FULFILLMENT_MODE_MISMATCH",
                    message="Pickup mode for this rental is DELIVERY, not SELF.",
                    status_code=409,
                )
            allowed = (
                (RentalStatus.CONFIRMED.value, RentalStatus.PICKUP_PENDING.value)
                if for_action == "GENERATE"
                else (RentalStatus.PICKUP_PENDING.value,)
            )
            if rental.status not in allowed:
                raise AnytimeError(
                    code="INVALID_STATE_TRANSITION",
                    message=f"SELF pickup handover cannot proceed in status {rental.status}.",
                    status_code=409,
                )
            return rental, None, rental.owner_id, rental.renter_id

        # SELF_RETURN: Renter hands item back to Owner -> Receiver=Owner, Giver=Renter.
        if rental.return_mode != FulfillmentMode.SELF.value:
            raise AnytimeError(
                code="FULFILLMENT_MODE_MISMATCH",
                message="Return mode for this rental is DELIVERY, not SELF.",
                status_code=409,
            )
        allowed = (
            (RentalStatus.ACTIVE.value, RentalStatus.RETURN_PENDING.value)
            if for_action == "GENERATE"
            else (RentalStatus.RETURN_PENDING.value,)
        )
        if rental.status not in allowed:
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=f"SELF return handover cannot proceed in status {rental.status}.",
                status_code=409,
            )
        return rental, None, rental.renter_id, rental.owner_id

    # DELIVERY_* scenarios
    if delivery_job_id is None:
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="delivery_job_id is required for delivery handover scenarios.",
            status_code=400,
        )

    job = _load_job_with_relations(db, job_id=delivery_job_id, for_update=True)
    if job.rental_id != rental.id:
        raise AnytimeError(
            code="JOB_RENTAL_MISMATCH",
            message="Delivery job does not belong to the specified rental.",
            status_code=400,
        )
    if job.assigned_partner_id is None:
        raise AnytimeError(
            code="JOB_NOT_ASSIGNED",
            message="Delivery job has no assigned partner.",
            status_code=409,
        )
    assert_partner_eligible(db, partner_user_id=job.assigned_partner_id, require_available=False)

    if handover_type in (
        HandoverType.DELIVERY_PICKUP_COLLECTION,
        HandoverType.DELIVERY_PICKUP_DROPOFF,
    ):
        if (
            rental.pickup_mode != FulfillmentMode.DELIVERY.value
            or job.leg_type != DeliveryLegType.PICKUP.value
        ):
            raise AnytimeError(
                code="FULFILLMENT_MODE_MISMATCH",
                message="Delivery job does not match rental PICKUP delivery leg.",
                status_code=409,
            )
        if rental.status not in (
            RentalStatus.CONFIRMED.value,
            RentalStatus.PICKUP_PENDING.value,
        ):
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=f"Rental status ({rental.status}) cannot proceed with pickup delivery.",
                status_code=409,
            )
        if handover_type == HandoverType.DELIVERY_PICKUP_COLLECTION:
            if job.status != DeliveryLegStatus.PARTNER_TO_PICKUP.value:
                raise AnytimeError(
                    code="INVALID_STATE_TRANSITION",
                    message=(
                        "Collection handover requires partner status PARTNER_TO_PICKUP "
                        f"(current: {job.status})."
                    ),
                    status_code=409,
                )
            # Owner gives to Partner -> Receiver=Partner, Giver=Owner.
            return rental, job, rental.owner_id, job.assigned_partner_id

        allowed_job = (
            (DeliveryLegStatus.ITEM_COLLECTED.value, DeliveryLegStatus.IN_TRANSIT.value)
            if for_action == "GENERATE"
            else (DeliveryLegStatus.IN_TRANSIT.value,)
        )
        if job.status not in allowed_job:
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=(
                    f"Pickup drop-off handover cannot proceed in job status {job.status}."
                ),
                status_code=409,
            )
        # Partner gives to Renter -> Receiver=Renter, Giver=Partner.
        return rental, job, job.assigned_partner_id, rental.renter_id

    # DELIVERY_RETURN_COLLECTION or DELIVERY_RETURN_DROPOFF
    if (
        rental.return_mode != FulfillmentMode.DELIVERY.value
        or job.leg_type != DeliveryLegType.RETURN.value
    ):
        raise AnytimeError(
            code="FULFILLMENT_MODE_MISMATCH",
            message="Delivery job does not match rental RETURN delivery leg.",
            status_code=409,
        )
    if rental.status not in (
        RentalStatus.ACTIVE.value,
        RentalStatus.RETURN_PENDING.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Rental status ({rental.status}) cannot proceed with return delivery.",
            status_code=409,
        )

    if handover_type == HandoverType.DELIVERY_RETURN_COLLECTION:
        if job.status != DeliveryLegStatus.PARTNER_TO_PICKUP.value:
            raise AnytimeError(
                code="INVALID_STATE_TRANSITION",
                message=(
                    "Return collection handover requires PARTNER_TO_PICKUP status "
                    f"(current: {job.status})."
                ),
                status_code=409,
            )
        # Renter gives to Partner -> Receiver=Partner, Giver=Renter.
        return rental, job, rental.renter_id, job.assigned_partner_id

    allowed_job = (
        (DeliveryLegStatus.ITEM_COLLECTED.value, DeliveryLegStatus.IN_TRANSIT.value)
        if for_action == "GENERATE"
        else (DeliveryLegStatus.IN_TRANSIT.value,)
    )
    if job.status not in allowed_job:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Return drop-off handover cannot proceed in job status {job.status}.",
            status_code=409,
        )
    # Partner gives to Owner -> Receiver=Owner, Giver=Partner.
    return rental, job, job.assigned_partner_id, rental.owner_id


def _record_handover_audit(
    db: Session,
    *,
    rental: Rental,
    job: DeliveryJob | None,
    actor_id: UUID,
    rental_event_type: str,
    delivery_event_type: str | None,
    from_rental_status: str,
    to_rental_status: str,
    from_job_status: str | None,
    to_job_status: str | None,
    metadata: dict[str, object],
) -> None:
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=rental_event_type,
            from_status=from_rental_status,
            to_status=to_rental_status,
            metadata_json=metadata,
        )
    )
    if job is not None and delivery_event_type is not None:
        db.add(
            DeliveryJobEvent(
                job_id=job.id,
                actor_id=actor_id,
                event_type=delivery_event_type,
                from_status=from_job_status,
                to_status=to_job_status,
                metadata_json=metadata,
            )
        )


def generate_handover_code(
    db: Session,
    *,
    actor_id: UUID,
    payload: HandoverCodeGenerateRequest,
    settings: Settings,
) -> HandoverCodeGenerateOut:
    """Designated Receiver generates a fresh 6-digit In-App Handover Code."""
    rental, job, giver_id, receiver_id = _resolve_handover_parties(
        db,
        rental_id=payload.rental_id,
        delivery_job_id=payload.delivery_job_id,
        handover_type=payload.handover_type,
        pass_token=payload.rental_pass_token,
        for_action="GENERATE",
    )

    if actor_id != receiver_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the designated receiving party can generate the In-App Handover Code.",
            status_code=403,
        )

    now = datetime.now(UTC)
    existing_prior = list(
        db.scalars(
            select(HandoverVerification)
            .where(
                HandoverVerification.rental_id == rental.id,
                HandoverVerification.handover_type == payload.handover_type.value,
                HandoverVerification.delivery_job_id == (job.id if job else None),
                HandoverVerification.status.in_(
                    [
                        HandoverVerificationStatus.PENDING.value,
                        HandoverVerificationStatus.EXPIRED.value,
                        HandoverVerificationStatus.LOCKED.value,
                    ]
                ),
            )
            .order_by(HandoverVerification.created_at.desc())
            .with_for_update()
        ).all()
    )
    _expire_stale_records(db, existing_prior)

    active_pending = [
        rec
        for rec in existing_prior
        if rec.status == HandoverVerificationStatus.PENDING.value
    ]
    if active_pending:
        latest = active_pending[0]
        cooldown_until = ensure_utc(latest.created_at) + timedelta(
            seconds=settings.handover_resend_cooldown_seconds
        )
        if cooldown_until > now and latest.attempt_count == 0:
            raise AnytimeError(
                code="HANDOVER_CODE_COOLDOWN_ACTIVE",
                message="Please wait before generating a new handover code.",
                status_code=429,
            )

    for rec in existing_prior:
        rec.status = HandoverVerificationStatus.SUPERSEDED.value
        rec.invalidated_at = rec.invalidated_at or now

    raw_code = generate_six_digit_code(settings.handover_code_length)
    salt = secrets.token_hex(16)
    expires_at = now + timedelta(seconds=settings.handover_code_expiry_seconds)
    scope_id = job.id if job is not None else rental.id

    record = HandoverVerification(
        rental_id=rental.id,
        delivery_job_id=job.id if job is not None else None,
        handover_type=payload.handover_type.value,
        giver_user_id=giver_id,
        receiver_user_id=receiver_id,
        code_hash=hash_verification_code(
            scope_id=scope_id,
            purpose=payload.handover_type.value,
            salt=salt,
            code=raw_code,
            secret_key=settings.jwt_secret_key,
        ),
        code_salt=salt,
        expires_at=expires_at,
        max_attempts=settings.handover_max_attempts,
        status=HandoverVerificationStatus.PENDING.value,
        created_at=now,
        updated_at=now,
    )
    db.add(record)
    db.flush()

    prev_rental_status = rental.status
    if (
        payload.handover_type == HandoverType.SELF_PICKUP
        and rental.status == RentalStatus.CONFIRMED.value
    ):
        rental.status = RentalStatus.PICKUP_PENDING.value
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.PICKUP_INITIATED.value,
                from_status=prev_rental_status,
                to_status=rental.status,
                metadata_json={"handover_type": payload.handover_type.value},
            )
        )
    elif (
        payload.handover_type == HandoverType.SELF_RETURN
        and rental.status == RentalStatus.ACTIVE.value
    ):
        rental.status = RentalStatus.RETURN_PENDING.value
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.RETURN_INITIATED.value,
                from_status=prev_rental_status,
                to_status=rental.status,
                metadata_json={"handover_type": payload.handover_type.value},
            )
        )

    _record_handover_audit(
        db,
        rental=rental,
        job=job,
        actor_id=actor_id,
        rental_event_type=RentalEventType.HANDOVER_CODE_GENERATED.value,
        delivery_event_type=(
            DeliveryEventType.HANDOVER_CODE_GENERATED.value if job is not None else None
        ),
        from_rental_status=prev_rental_status,
        to_rental_status=rental.status,
        from_job_status=job.status if job is not None else None,
        to_job_status=job.status if job is not None else None,
        metadata={
            "handover_id": str(record.id),
            "handover_type": payload.handover_type.value,
            "expires_at": expires_at.isoformat(),
        },
    )
    db.commit()

    viewer_is_participant = actor_id in (rental.owner_id, rental.renter_id)
    rental_out = (
        serialize_rental(
            load_rental_for_participant(db, rental_id=rental.id, user_id=actor_id)
        )
        if viewer_is_participant
        else None
    )
    job_out = None
    if job is not None:
        loaded_job = _load_job_with_relations(db, job_id=job.id)
        job_role: Literal["PARTNER", "PARTICIPANT"] = (
            "PARTNER" if actor_id == job.assigned_partner_id else "PARTICIPANT"
        )
        job_out = serialize_job(
            loaded_job,
            viewer_role=job_role,
            viewer_user_id=actor_id,
        )

    return HandoverCodeGenerateOut(
        verification=serialize_handover(
            record,
            rental_code=rental.rental_code,
            job_code=job.job_code if job is not None else None,
            viewer_user_id=actor_id,
        ),
        handover_code=raw_code,
        expires_in_seconds=settings.handover_code_expiry_seconds,
        rental=rental_out,
        delivery_job=job_out,
    )


def verify_handover_code(
    db: Session,
    *,
    actor_id: UUID,
    payload: HandoverCodeVerifyRequest,
    settings: Settings,
) -> HandoverVerifyOut:
    """Designated Giver verifies the In-App Handover Code and completes the handover."""
    rental, job, giver_id, _receiver_id = _resolve_handover_parties(
        db,
        rental_id=payload.rental_id,
        delivery_job_id=payload.delivery_job_id,
        handover_type=payload.handover_type,
        pass_token=payload.rental_pass_token,
        for_action="VERIFY",
    )

    if actor_id != giver_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the designated handing-over party can verify the handover code.",
            status_code=403,
        )

    now = datetime.now(UTC)
    stmt = (
        select(HandoverVerification)
        .where(
            HandoverVerification.rental_id == rental.id,
            HandoverVerification.handover_type == payload.handover_type.value,
            HandoverVerification.delivery_job_id == (job.id if job else None),
            HandoverVerification.status != HandoverVerificationStatus.SUPERSEDED.value,
            HandoverVerification.status != HandoverVerificationStatus.CANCELLED.value,
        )
        .order_by(HandoverVerification.created_at.desc())
        .with_for_update()
    )
    record = db.scalar(stmt)
    if record is None:
        raise AnytimeError(
            code="HANDOVER_CODE_NOT_FOUND",
            message="No active In-App Handover Code has been generated for this handover.",
            status_code=400,
        )
    if (
        record.status == HandoverVerificationStatus.VERIFIED.value
        or record.verified_at is not None
    ):
        raise AnytimeError(
            code="HANDOVER_CODE_ALREADY_USED",
            message="This handover code has already been used and cannot be reused.",
            status_code=400,
        )
    if (
        record.status == HandoverVerificationStatus.LOCKED.value
        or record.attempt_count >= record.max_attempts
    ):
        raise AnytimeError(
            code="HANDOVER_ATTEMPTS_EXCEEDED",
            message="Maximum handover verification attempts exceeded. Generate a fresh code.",
            status_code=429,
        )
    if (
        record.status == HandoverVerificationStatus.EXPIRED.value
        or ensure_utc(record.expires_at) <= now
    ):
        record.status = HandoverVerificationStatus.EXPIRED.value
        record.invalidated_at = now
        db.commit()
        raise AnytimeError(
            code="HANDOVER_CODE_EXPIRED",
            message="This handover code has expired. Generate a fresh code.",
            status_code=400,
        )
    if record.cooldown_until is not None and ensure_utc(record.cooldown_until) > now:
        raise AnytimeError(
            code="HANDOVER_COOLDOWN_ACTIVE",
            message="Too many incorrect attempts; wait briefly before retrying.",
            status_code=429,
        )

    scope_id = job.id if job is not None else rental.id
    is_valid = verify_code_hash(
        scope_id=scope_id,
        purpose=payload.handover_type.value,
        salt=record.code_salt,
        candidate_code=payload.handover_code,
        expected_hash=record.code_hash,
        secret_key=settings.jwt_secret_key,
    )
    if not is_valid:
        record.attempt_count += 1
        record.last_attempt_at = now
        if record.attempt_count >= record.max_attempts:
            record.status = HandoverVerificationStatus.LOCKED.value
            record.invalidated_at = now
        elif record.attempt_count >= 3:
            record.cooldown_until = now + timedelta(
                seconds=settings.handover_verify_cooldown_seconds
            )

        _record_handover_audit(
            db,
            rental=rental,
            job=job,
            actor_id=actor_id,
            rental_event_type=RentalEventType.HANDOVER_VERIFICATION_FAILED.value,
            delivery_event_type=(
                DeliveryEventType.HANDOVER_VERIFICATION_FAILED.value
                if job is not None
                else None
            ),
            from_rental_status=rental.status,
            to_rental_status=rental.status,
            from_job_status=job.status if job is not None else None,
            to_job_status=job.status if job is not None else None,
            metadata={
                "handover_id": str(record.id),
                "handover_type": payload.handover_type.value,
                "attempt_count": record.attempt_count,
            },
        )
        db.commit()

        if record.status == HandoverVerificationStatus.LOCKED.value:
            raise AnytimeError(
                code="HANDOVER_ATTEMPTS_EXCEEDED",
                message="Maximum handover verification attempts exceeded. Generate a fresh code.",
                status_code=429,
            )
        raise AnytimeError(
            code="INVALID_HANDOVER_CODE",
            message="Incorrect In-App Handover Code.",
            status_code=400,
            details={"attempts_remaining": record.max_attempts - record.attempt_count},
        )

    # Mark code immediately verified & invalidated.
    record.status = HandoverVerificationStatus.VERIFIED.value
    record.verified_at = now
    record.invalidated_at = now

    prev_rental_status = rental.status
    prev_job_status = job.status if job is not None else None

    if payload.handover_type == HandoverType.SELF_PICKUP:
        rental.status = RentalStatus.ACTIVE.value
        rental.pickup_verified_at = now
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.PICKUP_VERIFIED.value,
                from_status=prev_rental_status,
                to_status=rental.status,
                metadata_json={
                    "handover_id": str(record.id),
                    "handover_type": payload.handover_type.value,
                    "verified_at": now.isoformat(),
                },
            )
        )
    elif payload.handover_type == HandoverType.SELF_RETURN:
        rental.status = RentalStatus.RETURNED.value
        rental.return_verified_at = now
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.RETURN_VERIFIED.value,
                from_status=prev_rental_status,
                to_status=rental.status,
                metadata_json={
                    "handover_id": str(record.id),
                    "handover_type": payload.handover_type.value,
                    "verified_at": now.isoformat(),
                },
            )
        )
    elif payload.handover_type == HandoverType.DELIVERY_PICKUP_COLLECTION:
        assert job is not None
        job.status = DeliveryLegStatus.ITEM_COLLECTED.value
        job.collected_at = now
        if rental.status == RentalStatus.CONFIRMED.value:
            rental.status = RentalStatus.PICKUP_PENDING.value
        _record_handover_audit(
            db,
            rental=rental,
            job=job,
            actor_id=actor_id,
            rental_event_type=RentalEventType.PICKUP_INITIATED.value,
            delivery_event_type=DeliveryEventType.COLLECTION_VERIFIED.value,
            from_rental_status=prev_rental_status,
            to_rental_status=rental.status,
            from_job_status=prev_job_status,
            to_job_status=job.status,
            metadata={
                "handover_id": str(record.id),
                "handover_type": payload.handover_type.value,
                "delivery_job_code": job.job_code,
            },
        )
    elif payload.handover_type == HandoverType.DELIVERY_PICKUP_DROPOFF:
        assert job is not None
        from app.modules.location.tracking_service import stop_job_tracking_in_tx

        job.status = DeliveryLegStatus.DELIVERED.value
        job.completed_at = now
        stop_job_tracking_in_tx(
            job,
            now=now,
            reason="DELIVERY_COMPLETED",
            clear_coordinates=True,
        )
        rental.status = RentalStatus.ACTIVE.value
        rental.pickup_verified_at = now
        _record_handover_audit(
            db,
            rental=rental,
            job=job,
            actor_id=actor_id,
            rental_event_type=RentalEventType.PICKUP_VERIFIED.value,
            delivery_event_type=DeliveryEventType.DELIVERY_VERIFIED.value,
            from_rental_status=prev_rental_status,
            to_rental_status=rental.status,
            from_job_status=prev_job_status,
            to_job_status=job.status,
            metadata={
                "handover_id": str(record.id),
                "handover_type": payload.handover_type.value,
                "fulfillment_mode": "DELIVERY",
                "delivery_job_code": job.job_code,
            },
        )
    elif payload.handover_type == HandoverType.DELIVERY_RETURN_COLLECTION:
        assert job is not None
        job.status = DeliveryLegStatus.ITEM_COLLECTED.value
        job.collected_at = now
        if rental.status == RentalStatus.ACTIVE.value:
            rental.status = RentalStatus.RETURN_PENDING.value
        _record_handover_audit(
            db,
            rental=rental,
            job=job,
            actor_id=actor_id,
            rental_event_type=RentalEventType.RETURN_INITIATED.value,
            delivery_event_type=DeliveryEventType.COLLECTION_VERIFIED.value,
            from_rental_status=prev_rental_status,
            to_rental_status=rental.status,
            from_job_status=prev_job_status,
            to_job_status=job.status,
            metadata={
                "handover_id": str(record.id),
                "handover_type": payload.handover_type.value,
                "delivery_job_code": job.job_code,
            },
        )
    elif payload.handover_type == HandoverType.DELIVERY_RETURN_DROPOFF:
        assert job is not None
        from app.modules.location.tracking_service import stop_job_tracking_in_tx

        job.status = DeliveryLegStatus.RETURNED_TO_ORIGIN.value
        job.completed_at = now
        stop_job_tracking_in_tx(
            job,
            now=now,
            reason="RETURN_COMPLETED",
            clear_coordinates=True,
        )
        rental.status = RentalStatus.RETURNED.value
        rental.return_verified_at = now
        _record_handover_audit(
            db,
            rental=rental,
            job=job,
            actor_id=actor_id,
            rental_event_type=RentalEventType.RETURN_VERIFIED.value,
            delivery_event_type=DeliveryEventType.DELIVERY_VERIFIED.value,
            from_rental_status=prev_rental_status,
            to_rental_status=rental.status,
            from_job_status=prev_job_status,
            to_job_status=job.status,
            metadata={
                "handover_id": str(record.id),
                "handover_type": payload.handover_type.value,
                "fulfillment_mode": "DELIVERY",
                "delivery_job_code": job.job_code,
            },
        )

    from app.modules.evidence_disputes.evidence_service import sync_checkpoint_on_handover

    if payload.handover_type == HandoverType.SELF_PICKUP:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
        )
    elif payload.handover_type == HandoverType.DELIVERY_PICKUP_COLLECTION:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=False,
        )
    elif payload.handover_type == HandoverType.DELIVERY_PICKUP_DROPOFF:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
            defer_role=EvidencePartyRole.RENTER,
        )
    elif payload.handover_type == HandoverType.SELF_RETURN:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
        )
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.POST_RETURN,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
        )
    elif payload.handover_type == HandoverType.DELIVERY_RETURN_COLLECTION:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
        )
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.POST_RETURN,
            actor_id=actor_id,
            now=now,
            lock_owner=False,
            lock_renter=True,
        )
    elif payload.handover_type == HandoverType.DELIVERY_RETURN_DROPOFF:
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.PRE_HANDOVER,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
        )
        sync_checkpoint_on_handover(
            db,
            rental=rental,
            stage=ConditionStage.POST_RETURN,
            actor_id=actor_id,
            now=now,
            lock_owner=True,
            lock_renter=True,
            defer_role=EvidencePartyRole.OWNER,
        )

    for uid in (rental.owner_id, rental.renter_id):
        create_notification(
            db,
            user_id=uid,
            category=NotificationCategory.HANDOVER_COMPLETE,
            title=f"Handover Verified ({rental.rental_code})",
            body=(
                f"{payload.handover_type.value.replace('_', ' ').title()} "
                f"verified for {rental.rental_code}."
            ),
            entity_type="rental",
            entity_id=str(rental.id),
            dedupe_key=f"hnd_ok:{record.id}:{uid}",
        )
        if rental.status == RentalStatus.RETURNED.value:
            create_notification(
                db,
                user_id=uid,
                category=NotificationCategory.REVIEW_REQUEST,
                title=f"Leave a Review ({rental.rental_code})",
                body=(
                    f"Rental {rental.rental_code} is returned. "
                    "Share verified feedback for your counterparty."
                ),
                entity_type="rental",
                entity_id=str(rental.id),
                dedupe_key=f"rev_req:{rental.id}:{uid}",
            )

    db.commit()

    viewer_is_participant = actor_id in (rental.owner_id, rental.renter_id)
    rental_out = (
        serialize_rental(
            load_rental_for_participant(db, rental_id=rental.id, user_id=actor_id)
        )
        if viewer_is_participant
        else None
    )
    job_out = None
    if job is not None:
        loaded_job = _load_job_with_relations(db, job_id=job.id)
        job_role: Literal["PARTNER", "PARTICIPANT"] = (
            "PARTNER" if actor_id == job.assigned_partner_id else "PARTICIPANT"
        )
        job_out = serialize_job(
            loaded_job,
            viewer_role=job_role,
            viewer_user_id=actor_id,
        )

    return HandoverVerifyOut(
        verification=serialize_handover(
            record,
            rental_code=rental.rental_code,
            job_code=job.job_code if job is not None else None,
            viewer_user_id=actor_id,
        ),
        rental=rental_out,
        delivery_job=job_out,
    )


def list_handovers_for_rental(
    db: Session,
    *,
    rental_id: UUID,
    viewer_user_id: UUID,
    is_admin: bool,
) -> list[HandoverVerificationOut]:
    """List non-secret handover verification statuses for an authorized rental participant."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Rental was not found.",
            status_code=404,
        )
    if not is_admin and viewer_user_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not authorized to inspect handovers for this rental.",
            status_code=403,
        )

    records = list(
        db.scalars(
            select(HandoverVerification)
            .where(HandoverVerification.rental_id == rental.id)
            .order_by(HandoverVerification.created_at.desc())
        ).all()
    )
    if _expire_stale_records(db, records):
        db.commit()

    jobs_by_id = {
        j.id: j.job_code
        for j in db.scalars(
            select(DeliveryJob).where(DeliveryJob.rental_id == rental.id)
        ).all()
    }
    return [
        serialize_handover(
            rec,
            rental_code=rental.rental_code,
            job_code=jobs_by_id.get(rec.delivery_job_id) if rec.delivery_job_id else None,
            viewer_user_id=viewer_user_id,
            is_admin=is_admin,
        )
        for rec in records
    ]


def list_handovers_for_job(
    db: Session,
    *,
    job_id: UUID,
    viewer_user_id: UUID,
    is_admin: bool,
) -> list[HandoverVerificationOut]:
    """List non-secret handover verification statuses for a delivery job."""
    job = _load_job_with_relations(db, job_id=job_id)
    if job.rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND",
            message="Linked rental was not found.",
            status_code=404,
        )
    is_participant = viewer_user_id in (job.rental.owner_id, job.rental.renter_id)
    is_assigned_partner = job.assigned_partner_id == viewer_user_id
    if not is_admin and not is_participant and not is_assigned_partner:
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not authorized to view handover status for this job.",
            status_code=403,
        )

    records = list(
        db.scalars(
            select(HandoverVerification)
            .where(HandoverVerification.delivery_job_id == job.id)
            .order_by(HandoverVerification.created_at.desc())
        ).all()
    )
    if _expire_stale_records(db, records):
        db.commit()

    return [
        serialize_handover(
            rec,
            rental_code=job.rental.rental_code,
            job_code=job.job_code,
            viewer_user_id=viewer_user_id,
            is_admin=is_admin,
        )
        for rec in records
    ]
