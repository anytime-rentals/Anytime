import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import ensure_utc
from app.core.enums import (
    DeliveryComplaintStatus,
    DeliveryEventType,
    DeliveryLegStatus,
    DeliveryLegType,
    FulfillmentMode,
    HandoverVerificationStatus,
    NotificationCategory,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.models import (
    DeliveryComplaint,
    DeliveryConversation,
    DeliveryJob,
    DeliveryJobEvent,
    HandoverVerification,
    Item,
    Rental,
    User,
)
from app.modules.chat.service import revoke_partner_chat_on_reassignment
from app.modules.delivery.eligibility_service import (
    assert_partner_eligible,
    service_area_matches,
)
from app.modules.delivery.pricing_service import (
    HaversineDistanceProvider,
    resolve_pricing_config,
)
from app.modules.notifications.service import create_notification
from app.schemas import (
    AssignedPartnerPublicOut,
    DeliveryComplaintCreateRequest,
    DeliveryComplaintOut,
    DeliveryJobEventOut,
    DeliveryJobOut,
    DeliveryPartnerSummaryOut,
)

_JOB_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_ACTIVE_PARTNER_ADDRESS_STATUSES = {
    DeliveryLegStatus.ACCEPTED.value,
    DeliveryLegStatus.PARTNER_TO_PICKUP.value,
    DeliveryLegStatus.ITEM_COLLECTED.value,
    DeliveryLegStatus.IN_TRANSIT.value,
}


def generate_job_code() -> str:
    """Generate a non-guessable delivery job reference code."""
    suffix = "".join(secrets.choice(_JOB_CODE_ALPHABET) for _ in range(8))
    return f"DLV-{suffix}"


def _serialize_events(events: list[DeliveryJobEvent]) -> list[DeliveryJobEventOut]:
    return [
        DeliveryJobEventOut(
            id=ev.id,
            job_id=ev.job_id,
            actor_id=ev.actor_id,
            event_type=DeliveryEventType(ev.event_type),
            from_status=(
                DeliveryLegStatus(ev.from_status) if ev.from_status else None
            ),
            to_status=DeliveryLegStatus(ev.to_status) if ev.to_status else None,
            metadata=dict(ev.metadata_json or {}),
            created_at=ensure_utc(ev.created_at),
        )
        for ev in events
    ]


def _serialize_assigned_partner(job: DeliveryJob) -> AssignedPartnerPublicOut | None:
    if job.assigned_partner is None or job.assigned_partner_id is None:
        return None
    full_name = (
        job.assigned_partner.profile.full_name
        if job.assigned_partner.profile
        else "Assigned Partner"
    )
    first_name = full_name.split()[0] if full_name else "Partner"
    dp = job.assigned_partner.delivery_partner_profile
    return AssignedPartnerPublicOut(
        partner_id=job.assigned_partner_id,
        display_name=first_name,
        vehicle_type=dp.vehicle_type if dp else "Vehicle",
        vehicle_details=dp.vehicle_details if dp else None,
    )


def serialize_job(
    job: DeliveryJob,
    *,
    viewer_role: str,
    viewer_user_id: UUID | None = None,
) -> DeliveryJobOut:
    """Serialize DeliveryJob enforcing strict privacy rules per viewer role."""
    reveal_addresses = False
    if viewer_role == "ADMIN":
        reveal_addresses = True
    elif (
        viewer_role == "PARTNER"
        and viewer_user_id is not None
        and job.assigned_partner_id == viewer_user_id
        and job.status in _ACTIVE_PARTNER_ADDRESS_STATUSES
    ):
        reveal_addresses = True
    elif viewer_role == "PARTICIPANT":
        # Owner and renter are parties to their own rental; hide only internal fields.
        reveal_addresses = True

    return DeliveryJobOut(
        id=job.id,
        job_code=job.job_code,
        rental_id=job.rental_id,
        rental_code=job.rental_code,
        leg_type=DeliveryLegType(job.leg_type),
        status=DeliveryLegStatus(job.status),
        assigned_partner_id=job.assigned_partner_id,
        offered_to_partner_id=job.offered_to_partner_id,
        offer_expires_at=(
            ensure_utc(job.offer_expires_at) if job.offer_expires_at else None
        ),
        assigned_partner=_serialize_assigned_partner(job),
        city=job.city,
        service_area=job.service_area,
        origin_neighborhood=job.origin_neighborhood,
        destination_neighborhood=job.destination_neighborhood,
        origin_address=job.origin_address if reveal_addresses else None,
        destination_address=job.destination_address if reveal_addresses else None,
        origin_latitude=job.origin_latitude if reveal_addresses else None,
        origin_longitude=job.origin_longitude if reveal_addresses else None,
        destination_latitude=job.destination_latitude if reveal_addresses else None,
        destination_longitude=job.destination_longitude if reveal_addresses else None,
        estimated_distance_km=job.estimated_distance_km,
        tracking_active=job.tracking_active,
        currency=job.currency,
        delivery_fee_paise=job.delivery_fee_paise,
        pricing_rule_code=job.pricing_rule_code,
        accepted_at=ensure_utc(job.accepted_at) if job.accepted_at else None,
        collected_at=ensure_utc(job.collected_at) if job.collected_at else None,
        in_transit_at=ensure_utc(job.in_transit_at) if job.in_transit_at else None,
        completed_at=ensure_utc(job.completed_at) if job.completed_at else None,
        failed_at=ensure_utc(job.failed_at) if job.failed_at else None,
        cancelled_at=ensure_utc(job.cancelled_at) if job.cancelled_at else None,
        failure_reason=job.failure_reason,
        cancellation_reason=job.cancellation_reason,
        events=_serialize_events(job.events),
        created_at=ensure_utc(job.created_at),
    )


def create_delivery_jobs_for_rental_in_tx(
    db: Session,
    *,
    rental: Rental,
    item: Item,
    actor_id: UUID,
) -> list[DeliveryJob]:
    """Create independent PICKUP and/or RETURN delivery jobs inside rental confirmation tx."""
    pricing_rule = resolve_pricing_config(db, city=item.city)
    owner_location = (
        item.pickup_address
        or (f"{item.neighborhood}, {item.city}" if item.neighborhood else item.city)
    )
    renter_location = (
        rental.delivery_address_snapshot or f"{item.city} (renter-specified address)"
    )

    distance_km: float | None = None
    if rental.delivery_latitude is not None and rental.delivery_longitude is not None:
        distance_km = round(
            HaversineDistanceProvider().estimate_distance_km(
                origin_lat=item.latitude,
                origin_lng=item.longitude,
                dest_lat=rental.delivery_latitude,
                dest_lng=rental.delivery_longitude,
            ),
            2,
        )

    legs_to_create: list[
        tuple[
            DeliveryLegType,
            int,
            str,
            str,
            str | None,
            str | None,
            float | None,
            float | None,
            float | None,
            float | None,
        ]
    ] = []
    if rental.pickup_mode == FulfillmentMode.DELIVERY.value:
        legs_to_create.append(
            (
                DeliveryLegType.PICKUP,
                rental.agreed_pickup_delivery_fee_paise,
                owner_location,
                renter_location,
                item.neighborhood,
                item.city,
                item.latitude,
                item.longitude,
                rental.delivery_latitude,
                rental.delivery_longitude,
            )
        )
    if rental.return_mode == FulfillmentMode.DELIVERY.value:
        legs_to_create.append(
            (
                DeliveryLegType.RETURN,
                rental.agreed_return_delivery_fee_paise,
                renter_location,
                owner_location,
                item.city,
                item.neighborhood,
                rental.delivery_latitude,
                rental.delivery_longitude,
                item.latitude,
                item.longitude,
            )
        )

    created_jobs: list[DeliveryJob] = []
    for (
        leg_type,
        fee_paise,
        origin_addr,
        dest_addr,
        orig_hood,
        dest_hood,
        orig_lat,
        orig_lng,
        dest_lat,
        dest_lng,
    ) in legs_to_create:
        job_code = generate_job_code()
        while (
            db.scalar(select(DeliveryJob.id).where(DeliveryJob.job_code == job_code))
            is not None
        ):
            job_code = generate_job_code()

        job = DeliveryJob(
            job_code=job_code,
            rental_id=rental.id,
            rental_code=rental.rental_code,
            leg_type=leg_type.value,
            status=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
            city=item.city,
            service_area=item.city,
            origin_neighborhood=orig_hood,
            destination_neighborhood=dest_hood,
            origin_address=origin_addr,
            destination_address=dest_addr,
            origin_latitude=orig_lat,
            origin_longitude=orig_lng,
            destination_latitude=dest_lat,
            destination_longitude=dest_lng,
            estimated_distance_km=distance_km,
            currency=rental.currency,
            delivery_fee_paise=fee_paise,
            pricing_rule_code=pricing_rule.code,
        )
        db.add(job)
        db.flush()

        db.add(
            DeliveryJobEvent(
                job_id=job.id,
                actor_id=actor_id,
                event_type=DeliveryEventType.JOB_CREATED.value,
                from_status=None,
                to_status=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
                metadata_json={
                    "rental_code": rental.rental_code,
                    "leg_type": leg_type.value,
                    "delivery_fee_paise": fee_paise,
                },
            )
        )
        created_jobs.append(job)

    db.flush()
    return created_jobs


def cancel_uncollected_jobs_for_rental_in_tx(
    db: Session,
    *,
    rental_id: UUID,
    actor_id: UUID,
    reason: str | None,
) -> None:
    """Cancel any open/uncollected delivery jobs when a rental is cancelled."""
    now = datetime.now(UTC)
    jobs = list(
        db.scalars(
            select(DeliveryJob).where(
                DeliveryJob.rental_id == rental_id,
                DeliveryJob.status.in_(
                    [
                        DeliveryLegStatus.PENDING_ASSIGNMENT.value,
                        DeliveryLegStatus.OFFERED.value,
                        DeliveryLegStatus.ACCEPTED.value,
                        DeliveryLegStatus.PARTNER_TO_PICKUP.value,
                    ]
                ),
            )
        ).all()
    )
    from app.modules.location.tracking_service import stop_job_tracking_in_tx

    for job in jobs:
        prev = job.status
        job.status = DeliveryLegStatus.CANCELLED.value
        job.cancelled_at = now
        job.cancellation_reason = reason or "RENTAL_CANCELLED"
        job.offered_to_partner_id = None
        job.offer_expires_at = None
        stop_job_tracking_in_tx(
            job,
            now=now,
            reason="JOB_CANCELLED",
            clear_coordinates=True,
        )
        db.add(
            DeliveryJobEvent(
                job_id=job.id,
                actor_id=actor_id,
                event_type=DeliveryEventType.JOB_CANCELLED.value,
                from_status=prev,
                to_status=DeliveryLegStatus.CANCELLED.value,
                metadata_json={"reason": job.cancellation_reason},
            )
        )
    db.flush()


def expire_stale_offers(db: Session, jobs: list[DeliveryJob]) -> bool:
    """Release expired OFFERED jobs back to PENDING_ASSIGNMENT."""
    now = datetime.now(UTC)
    changed = False
    for job in jobs:
        if (
            job.status == DeliveryLegStatus.OFFERED.value
            and job.offer_expires_at is not None
            and ensure_utc(job.offer_expires_at) <= now
        ):
            expired_partner = job.offered_to_partner_id
            job.status = DeliveryLegStatus.PENDING_ASSIGNMENT.value
            job.offered_to_partner_id = None
            job.offer_expires_at = None
            db.add(
                DeliveryJobEvent(
                    job_id=job.id,
                    actor_id=None,
                    event_type=DeliveryEventType.JOB_OFFER_EXPIRED.value,
                    from_status=DeliveryLegStatus.OFFERED.value,
                    to_status=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
                    metadata_json={
                        "expired_partner_id": (
                            str(expired_partner) if expired_partner else None
                        )
                    },
                )
            )
            changed = True
    if changed:
        db.flush()
    return changed


def _load_job_with_relations(
    db: Session,
    *,
    job_id: UUID,
    for_update: bool = False,
) -> DeliveryJob:
    stmt = (
        select(DeliveryJob)
        .execution_options(populate_existing=True)
        .options(
            selectinload(DeliveryJob.rental),
            selectinload(DeliveryJob.assigned_partner).selectinload(User.profile),
            selectinload(DeliveryJob.assigned_partner).selectinload(
                User.delivery_partner_profile
            ),
            selectinload(DeliveryJob.events),
        )
        .where(DeliveryJob.id == job_id)
    )
    if for_update:
        stmt = stmt.with_for_update()

    job = db.scalar(stmt)
    if job is None:
        raise AnytimeError(
            code="DELIVERY_JOB_NOT_FOUND",
            message="Delivery job was not found.",
            status_code=404,
        )
    return job


def _is_job_actionable_for_rental(job: DeliveryJob) -> bool:
    if job.rental is None:
        return False
    if job.leg_type == DeliveryLegType.PICKUP.value:
        return job.rental.status in (
            RentalStatus.CONFIRMED.value,
            RentalStatus.PICKUP_PENDING.value,
        )
    return job.rental.status in (
        RentalStatus.ACTIVE.value,
        RentalStatus.RETURN_PENDING.value,
    )


def list_available_jobs_for_partner(
    db: Session,
    *,
    partner_id: UUID,
) -> list[DeliveryJobOut]:
    """List open or offered jobs matching an approved, available partner's service area."""
    _, profile = assert_partner_eligible(db, partner_user_id=partner_id)

    jobs = list(
        db.scalars(
            select(DeliveryJob)
            .execution_options(populate_existing=True)
            .options(
                selectinload(DeliveryJob.rental),
                selectinload(DeliveryJob.assigned_partner).selectinload(User.profile),
                selectinload(DeliveryJob.assigned_partner).selectinload(
                    User.delivery_partner_profile
                ),
                selectinload(DeliveryJob.events),
            )
            .where(
                DeliveryJob.status.in_(
                    [
                        DeliveryLegStatus.PENDING_ASSIGNMENT.value,
                        DeliveryLegStatus.OFFERED.value,
                    ]
                )
            )
            .order_by(DeliveryJob.created_at.desc())
        ).all()
    )
    if expire_stale_offers(db, jobs):
        db.commit()

    eligible_jobs: list[DeliveryJobOut] = []
    for job in jobs:
        if not _is_job_actionable_for_rental(job):
            continue
        if (
            job.status == DeliveryLegStatus.OFFERED.value
            and job.offered_to_partner_id != partner_id
        ):
            continue
        if not service_area_matches(
            partner_service_area=profile.service_area,
            job_city=job.city,
            job_area=job.service_area,
        ):
            continue
        eligible_jobs.append(
            serialize_job(job, viewer_role="PARTNER", viewer_user_id=partner_id)
        )
    return eligible_jobs


def list_jobs_for_partner(
    db: Session,
    *,
    partner_id: UUID,
) -> list[DeliveryJobOut]:
    """List jobs assigned or offered to this delivery partner."""
    assert_partner_eligible(
        db,
        partner_user_id=partner_id,
        require_available=False,
    )

    jobs = list(
        db.scalars(
            select(DeliveryJob)
            .execution_options(populate_existing=True)
            .options(
                selectinload(DeliveryJob.rental),
                selectinload(DeliveryJob.assigned_partner).selectinload(User.profile),
                selectinload(DeliveryJob.assigned_partner).selectinload(
                    User.delivery_partner_profile
                ),
                selectinload(DeliveryJob.events),
            )
            .where(
                (DeliveryJob.assigned_partner_id == partner_id)
                | (DeliveryJob.offered_to_partner_id == partner_id)
            )
            .order_by(DeliveryJob.updated_at.desc())
        ).all()
    )
    if expire_stale_offers(db, jobs):
        db.commit()
    return [
        serialize_job(j, viewer_role="PARTNER", viewer_user_id=partner_id)
        for j in jobs
        if j.assigned_partner_id == partner_id or j.offered_to_partner_id == partner_id
    ]


def get_partner_summary(db: Session, *, partner_id: UUID) -> DeliveryPartnerSummaryOut:
    """Compute partner dashboard summary strictly from recorded delivery jobs."""
    _, profile = assert_partner_eligible(
        db,
        partner_user_id=partner_id,
        require_available=False,
    )

    available_count = 0
    if profile.is_available:
        available_count = len(
            list_available_jobs_for_partner(db, partner_id=partner_id)
        )

    partner_jobs = list(
        db.scalars(
            select(DeliveryJob).where(DeliveryJob.assigned_partner_id == partner_id)
        ).all()
    )
    assigned = sum(1 for j in partner_jobs if j.status == DeliveryLegStatus.ACCEPTED.value)
    active = sum(
        1
        for j in partner_jobs
        if j.status
        in (
            DeliveryLegStatus.PARTNER_TO_PICKUP.value,
            DeliveryLegStatus.ITEM_COLLECTED.value,
            DeliveryLegStatus.IN_TRANSIT.value,
        )
    )
    completed_jobs = [
        j
        for j in partner_jobs
        if j.status
        in (
            DeliveryLegStatus.DELIVERED.value,
            DeliveryLegStatus.RETURNED_TO_ORIGIN.value,
        )
    ]
    failed_or_cancelled = sum(
        1
        for j in partner_jobs
        if j.status
        in (DeliveryLegStatus.FAILED.value, DeliveryLegStatus.CANCELLED.value)
    )

    return DeliveryPartnerSummaryOut(
        available_jobs_count=available_count,
        assigned_jobs_count=assigned,
        active_jobs_count=active,
        completed_jobs_count=len(completed_jobs),
        cancelled_or_failed_jobs_count=failed_or_cancelled,
        recorded_completed_fees_paise=sum(j.delivery_fee_paise for j in completed_jobs),
    )


def get_job_detail(
    db: Session,
    *,
    job_id: UUID,
    viewer_user_id: UUID,
    is_admin: bool = False,
) -> DeliveryJobOut:
    """Retrieve delivery job strictly for assigned/offered partner, rental party, or Admin."""
    job = _load_job_with_relations(db, job_id=job_id)
    if expire_stale_offers(db, [job]):
        db.commit()
        job = _load_job_with_relations(db, job_id=job_id)

    if is_admin:
        return serialize_job(job, viewer_role="ADMIN")

    if job.rental and viewer_user_id in (job.rental.owner_id, job.rental.renter_id):
        return serialize_job(
            job, viewer_role="PARTICIPANT", viewer_user_id=viewer_user_id
        )

    if viewer_user_id in (job.assigned_partner_id, job.offered_to_partner_id):
        assert_partner_eligible(
            db, partner_user_id=viewer_user_id, require_available=False
        )
        return serialize_job(job, viewer_role="PARTNER", viewer_user_id=viewer_user_id)

    raise AnytimeError(
        code="FORBIDDEN",
        message="You are not authorized to access this delivery job.",
        status_code=403,
    )


def list_jobs_for_rental_participant(
    db: Session,
    *,
    rental_id: UUID,
    user_id: UUID,
) -> list[DeliveryJobOut]:
    """List delivery jobs linked to a rental for Owner or Renter."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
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

    jobs = list(
        db.scalars(
            select(DeliveryJob)
            .execution_options(populate_existing=True)
            .options(
                selectinload(DeliveryJob.assigned_partner).selectinload(User.profile),
                selectinload(DeliveryJob.assigned_partner).selectinload(
                    User.delivery_partner_profile
                ),
                selectinload(DeliveryJob.events),
            )
            .where(DeliveryJob.rental_id == rental_id)
            .order_by(DeliveryJob.created_at.asc())
        ).all()
    )
    return [
        serialize_job(j, viewer_role="PARTICIPANT", viewer_user_id=user_id)
        for j in jobs
    ]


def accept_delivery_job(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
) -> DeliveryJobOut:
    """Atomically accept an open or offered delivery job using row-level locking."""
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    expire_stale_offers(db, [job])

    assert_partner_eligible(
        db,
        partner_user_id=partner_id,
        job_city=job.city,
        job_area=job.service_area,
        require_available=True,
    )

    if job.assigned_partner_id is not None or job.status not in (
        DeliveryLegStatus.PENDING_ASSIGNMENT.value,
        DeliveryLegStatus.OFFERED.value,
    ):
        raise AnytimeError(
            code="JOB_ALREADY_ASSIGNED",
            message="This delivery job is no longer available for acceptance.",
            status_code=409,
        )

    if (
        job.status == DeliveryLegStatus.OFFERED.value
        and job.offered_to_partner_id != partner_id
    ):
        raise AnytimeError(
            code="JOB_OFFERED_TO_OTHER_PARTNER",
            message="This delivery job is currently offered to another partner.",
            status_code=409,
        )

    if not _is_job_actionable_for_rental(job):
        rental_status = job.rental.status if job.rental else "UNKNOWN"
        raise AnytimeError(
            code="RENTAL_NOT_READY_FOR_LEG",
            message=(
                f"Rental status ({rental_status}) is not ready "
                f"for {job.leg_type} delivery."
            ),
            status_code=409,
        )

    now = datetime.now(UTC)
    prev_status = job.status
    job.assigned_partner_id = partner_id
    job.offered_to_partner_id = None
    job.offer_expires_at = None
    job.status = DeliveryLegStatus.ACCEPTED.value
    job.accepted_at = now

    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.JOB_ACCEPTED.value,
            from_status=prev_status,
            to_status=DeliveryLegStatus.ACCEPTED.value,
            metadata_json={"partner_id": str(partner_id)},
        )
    )
    if job.rental is not None:
        for uid in (job.rental.owner_id, job.rental.renter_id):
            create_notification(
                db,
                user_id=uid,
                category=NotificationCategory.DELIVERY_ASSIGNMENT,
                title=f"Delivery Partner Assigned ({job.job_code})",
                body=(
                    f"A verified partner accepted {job.leg_type.lower()} delivery "
                    f"for rental {job.rental_code}."
                ),
                entity_type="delivery_job",
                entity_id=str(job.id),
                dedupe_key=f"job_acc:{job.id}:{partner_id}:{uid}",
            )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def _cancel_pending_job_handovers(db: Session, *, job_id: UUID, now: datetime) -> None:
    pending = list(
        db.scalars(
            select(HandoverVerification).where(
                HandoverVerification.delivery_job_id == job_id,
                HandoverVerification.status == HandoverVerificationStatus.PENDING.value,
            )
        ).all()
    )
    for rec in pending:
        rec.status = HandoverVerificationStatus.CANCELLED.value
        rec.invalidated_at = now


def reject_delivery_job(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
    reason: str,
) -> DeliveryJobOut:
    """Offered or assigned partner (prior to collection) rejects/releases the job."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    expire_stale_offers(db, [job])

    is_offered_to_me = (
        job.status == DeliveryLegStatus.OFFERED.value
        and job.offered_to_partner_id == partner_id
    )
    is_assigned_pre_collection = (
        job.assigned_partner_id == partner_id
        and job.status
        in (
            DeliveryLegStatus.ACCEPTED.value,
            DeliveryLegStatus.PARTNER_TO_PICKUP.value,
        )
    )
    if not is_offered_to_me and not is_assigned_pre_collection:
        raise AnytimeError(
            code="CANNOT_REJECT_JOB",
            message="Job cannot be rejected in its current state or by this partner.",
            status_code=409,
        )

    from app.modules.location.tracking_service import stop_job_tracking_in_tx

    prev_status = job.status
    now = datetime.now(UTC)
    _cancel_pending_job_handovers(db, job_id=job.id, now=now)
    stop_job_tracking_in_tx(
        job,
        now=now,
        reason="JOB_REJECTED_BY_PARTNER",
        clear_coordinates=True,
        revoked_partner_id=partner_id,
    )
    job.status = DeliveryLegStatus.PENDING_ASSIGNMENT.value
    job.assigned_partner_id = None
    job.offered_to_partner_id = None
    job.offer_expires_at = None
    job.accepted_at = None
    conv = db.scalar(
        select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == job.id)
    )
    if conv is not None:
        conv.assigned_partner_id = None

    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.JOB_REJECTED.value,
            from_status=prev_status,
            to_status=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
            metadata_json={"reason": reason},
        )
    )
    db.commit()
    if is_assigned_pre_collection:
        revoke_partner_chat_on_reassignment(
            job_id=job.id,
            previous_partner_id=partner_id,
            reason="JOB_RELEASED_BY_PARTNER",
        )
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def mark_partner_to_pickup(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
) -> DeliveryJobOut:
    """Assigned partner marks arrival/en-route to collection origin."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can update this delivery job.",
            status_code=403,
        )
    if job.status != DeliveryLegStatus.ACCEPTED.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "Job must be ACCEPTED before moving to "
                f"PARTNER_TO_PICKUP (current: {job.status})."
            ),
            status_code=409,
        )

    job.status = DeliveryLegStatus.PARTNER_TO_PICKUP.value
    job.tracking_active = True
    job.tracking_stopped_at = None
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.PARTNER_EN_ROUTE_PICKUP.value,
            from_status=DeliveryLegStatus.ACCEPTED.value,
            to_status=DeliveryLegStatus.PARTNER_TO_PICKUP.value,
            metadata_json={},
        )
    )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def mark_in_transit(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
) -> DeliveryJobOut:
    """Assigned partner transitions ITEM_COLLECTED job to IN_TRANSIT."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can update this delivery job.",
            status_code=403,
        )
    if job.status != DeliveryLegStatus.ITEM_COLLECTED.value:
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Collection verification is required before transit (current: {job.status}).",
            status_code=409,
        )

    now = datetime.now(UTC)
    job.status = DeliveryLegStatus.IN_TRANSIT.value
    job.in_transit_at = now
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.IN_TRANSIT_STARTED.value,
            from_status=DeliveryLegStatus.ITEM_COLLECTED.value,
            to_status=DeliveryLegStatus.IN_TRANSIT.value,
            metadata_json={},
        )
    )
    if job.rental is not None:
        notif_cat = (
            NotificationCategory.PICKUP_UPDATE
            if job.leg_type == DeliveryLegType.PICKUP.value
            else NotificationCategory.RETURN_UPDATE
        )
        for uid in (job.rental.owner_id, job.rental.renter_id):
            create_notification(
                db,
                user_id=uid,
                category=notif_cat,
                title=f"Delivery In Transit ({job.job_code})",
                body=(
                    f"Partner is now in transit for {job.leg_type.lower()} "
                    f"leg of {job.rental_code}."
                ),
                entity_type="delivery_job",
                entity_id=str(job.id),
            )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def fail_delivery_job(
    db: Session,
    *,
    partner_id: UUID,
    job_id: UUID,
    reason: str,
) -> DeliveryJobOut:
    """Mark an active delivery job FAILED without mutating the rental fulfilment state."""
    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can report failure on this job.",
            status_code=403,
        )
    if job.status not in (
        DeliveryLegStatus.ACCEPTED.value,
        DeliveryLegStatus.PARTNER_TO_PICKUP.value,
        DeliveryLegStatus.ITEM_COLLECTED.value,
        DeliveryLegStatus.IN_TRANSIT.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot mark job FAILED from status {job.status}.",
            status_code=409,
        )

    from app.modules.location.tracking_service import stop_job_tracking_in_tx

    now = datetime.now(UTC)
    prev = job.status
    _cancel_pending_job_handovers(db, job_id=job.id, now=now)
    stop_job_tracking_in_tx(
        job,
        now=now,
        reason="JOB_FAILED",
        clear_coordinates=True,
    )
    job.status = DeliveryLegStatus.FAILED.value
    job.failed_at = now
    job.failure_reason = reason
    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=partner_id,
            event_type=DeliveryEventType.JOB_FAILED.value,
            from_status=prev,
            to_status=DeliveryLegStatus.FAILED.value,
            metadata_json={"reason": reason},
        )
    )
    db.commit()
    return serialize_job(
        _load_job_with_relations(db, job_id=job.id),
        viewer_role="PARTNER",
        viewer_user_id=partner_id,
    )


def create_delivery_complaint(
    db: Session,
    *,
    user_id: UUID,
    job_id: UUID,
    payload: DeliveryComplaintCreateRequest,
) -> DeliveryComplaintOut:
    """Owner or renter files a complaint on a delivery job linked to their rental."""
    job = _load_job_with_relations(db, job_id=job_id)
    if job.rental is None or user_id not in (job.rental.owner_id, job.rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the rental owner or renter can file a delivery complaint.",
            status_code=403,
        )

    complaint = DeliveryComplaint(
        job_id=job.id,
        rental_id=job.rental_id,
        reported_by_user_id=user_id,
        reason_code=payload.reason_code.strip(),
        description=payload.description.strip(),
        status=DeliveryComplaintStatus.OPEN.value,
    )
    db.add(complaint)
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


def admin_assign_or_offer_job(
    db: Session,
    *,
    admin_id: UUID,
    job_id: UUID,
    partner_user_id: UUID,
    offer_expiry_minutes: int,
) -> DeliveryJobOut:
    """Admin offers/assigns an open delivery job to an eligible partner."""
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.status not in (
        DeliveryLegStatus.PENDING_ASSIGNMENT.value,
        DeliveryLegStatus.OFFERED.value,
        DeliveryLegStatus.FAILED.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Job in status {job.status} cannot be offered/reassigned.",
            status_code=409,
        )

    assert_partner_eligible(
        db,
        partner_user_id=partner_user_id,
        job_city=job.city,
        job_area=job.service_area,
        require_available=True,
    )

    from app.modules.location.tracking_service import stop_job_tracking_in_tx

    now = datetime.now(UTC)
    prev = job.status
    prev_partner = job.assigned_partner_id
    if prev_partner is not None:
        stop_job_tracking_in_tx(
            job,
            now=now,
            reason="JOB_REASSIGNED",
            clear_coordinates=True,
            revoked_partner_id=prev_partner,
        )
    job.status = DeliveryLegStatus.OFFERED.value
    job.assigned_partner_id = None
    job.offered_to_partner_id = partner_user_id
    job.offer_expires_at = now + timedelta(minutes=offer_expiry_minutes)
    if prev_partner is not None:
        conv = db.scalar(
            select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == job.id)
        )
        if conv is not None:
            conv.assigned_partner_id = None

    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=admin_id,
            event_type=(
                DeliveryEventType.JOB_REASSIGNED.value
                if prev in (DeliveryLegStatus.FAILED.value, DeliveryLegStatus.OFFERED.value)
                else DeliveryEventType.JOB_OFFERED.value
            ),
            from_status=prev,
            to_status=DeliveryLegStatus.OFFERED.value,
            metadata_json={
                "partner_user_id": str(partner_user_id),
                "offer_expires_at": job.offer_expires_at.isoformat(),
            },
        )
    )
    db.commit()
    if prev_partner is not None:
        revoke_partner_chat_on_reassignment(
            job_id=job.id,
            previous_partner_id=prev_partner,
            reason="JOB_REASSIGNED",
        )
    return serialize_job(_load_job_with_relations(db, job_id=job.id), viewer_role="ADMIN")


def admin_release_job_to_pool(
    db: Session,
    *,
    admin_id: UUID,
    job_id: UUID,
) -> DeliveryJobOut:
    """Admin returns a failed, offered, or pre-collection job back to PENDING_ASSIGNMENT."""
    job = _load_job_with_relations(db, job_id=job_id, for_update=True)
    if job.status not in (
        DeliveryLegStatus.OFFERED.value,
        DeliveryLegStatus.ACCEPTED.value,
        DeliveryLegStatus.PARTNER_TO_PICKUP.value,
        DeliveryLegStatus.FAILED.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot release job in status {job.status} back to pool.",
            status_code=409,
        )

    from app.modules.location.tracking_service import stop_job_tracking_in_tx

    prev = job.status
    prev_partner = job.assigned_partner_id
    now = datetime.now(UTC)
    _cancel_pending_job_handovers(db, job_id=job.id, now=now)
    stop_job_tracking_in_tx(
        job,
        now=now,
        reason="JOB_RELEASED",
        clear_coordinates=True,
        revoked_partner_id=prev_partner,
    )
    job.status = DeliveryLegStatus.PENDING_ASSIGNMENT.value
    job.assigned_partner_id = None
    job.offered_to_partner_id = None
    job.offer_expires_at = None
    job.accepted_at = None
    job.failed_at = None
    job.failure_reason = None
    if prev_partner is not None:
        conv = db.scalar(
            select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == job.id)
        )
        if conv is not None:
            conv.assigned_partner_id = None

    db.add(
        DeliveryJobEvent(
            job_id=job.id,
            actor_id=admin_id,
            event_type=DeliveryEventType.JOB_REASSIGNED.value,
            from_status=prev,
            to_status=DeliveryLegStatus.PENDING_ASSIGNMENT.value,
            metadata_json={"released_to_pool": True},
        )
    )
    db.commit()
    if prev_partner is not None:
        revoke_partner_chat_on_reassignment(
            job_id=job.id,
            previous_partner_id=prev_partner,
            reason="JOB_RELEASED_TO_POOL",
        )
    return serialize_job(_load_job_with_relations(db, job_id=job.id), viewer_role="ADMIN")
