import math
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    FulfillmentMode,
    NegotiationStatus,
    NotificationCategory,
    OfferStatus,
)
from app.core.exceptions import AnytimeError
from app.models import (
    Item,
    ItemAvailabilityBlock,
    NegotiationMessage,
    NegotiationOffer,
    RentalNegotiation,
    User,
)
from app.modules.delivery.pricing_service import calculate_delivery_quote
from app.modules.notifications.service import create_notification
from app.modules.rentals.rental_service import (
    create_confirmed_rental_in_tx,
    load_rental_for_participant,
    serialize_rental,
)
from app.schemas import (
    ConfirmNegotiationResponse,
    CounterOfferCreate,
    NegotiationMessageOut,
    NegotiationOfferOut,
    NegotiationOut,
    RentalRequestCreate,
)


def _compute_rental_total_paise(
    *,
    start_at: datetime,
    end_at: datetime,
    daily_rate_paise: int,
) -> int:
    duration_seconds = (ensure_utc(end_at) - ensure_utc(start_at)).total_seconds()
    billable_days = max(1, math.ceil(duration_seconds / 86400))
    return billable_days * daily_rate_paise


def _validate_fulfillment_modes(
    item: Item,
    *,
    pickup_mode: FulfillmentMode,
    return_mode: FulfillmentMode,
) -> None:
    # Self pickup and self return are permanently permitted.
    if pickup_mode == FulfillmentMode.DELIVERY and not item.allows_delivery_pickup:
        raise AnytimeError(
            code="DELIVERY_PICKUP_UNAVAILABLE",
            message="This listing does not support delivery pickup; self-pickup is available.",
            status_code=422,
        )
    if return_mode == FulfillmentMode.DELIVERY and not item.allows_delivery_return:
        raise AnytimeError(
            code="DELIVERY_RETURN_UNAVAILABLE",
            message="This listing does not support delivery return; self-return is available.",
            status_code=422,
        )


def _has_availability_conflict(
    db: Session,
    *,
    item_id: UUID,
    start_at: datetime,
    end_at: datetime,
) -> bool:
    req_start = ensure_utc(start_at)
    req_end = ensure_utc(end_at)
    blocks = list(
        db.scalars(
            select(ItemAvailabilityBlock).where(ItemAvailabilityBlock.item_id == item_id)
        ).all()
    )
    return any(
        ensure_utc(b.starts_at) < req_end and ensure_utc(b.ends_at) > req_start
        for b in blocks
    )


def _expire_if_elapsed(db: Session, negotiation: RentalNegotiation) -> bool:
    now = datetime.now(UTC)
    if (
        negotiation.status
        in (NegotiationStatus.REQUESTED.value, NegotiationStatus.NEGOTIATING.value)
        and ensure_utc(negotiation.expires_at) <= now
    ):
        negotiation.status = NegotiationStatus.EXPIRED.value
        for offer in negotiation.offers:
            if offer.status == OfferStatus.PENDING.value:
                offer.status = OfferStatus.EXPIRED.value
        db.flush()
        return True
    return False


def serialize_negotiation(negotiation: RentalNegotiation) -> NegotiationOut:
    """Serialize negotiation thread, immutable offer history, and messages."""
    owner_name = (
        negotiation.owner.profile.full_name
        if negotiation.owner and negotiation.owner.profile
        else "Owner"
    )
    renter_name = (
        negotiation.renter.profile.full_name
        if negotiation.renter and negotiation.renter.profile
        else "Renter"
    )
    return NegotiationOut(
        id=negotiation.id,
        item_id=negotiation.item_id,
        item_title=negotiation.item.title if negotiation.item else "",
        owner_id=negotiation.owner_id,
        owner_name=owner_name,
        renter_id=negotiation.renter_id,
        renter_name=renter_name,
        status=NegotiationStatus(negotiation.status),
        current_offer_id=negotiation.current_offer_id,
        confirmed_rental_id=negotiation.confirmed_rental_id,
        expires_at=ensure_utc(negotiation.expires_at),
        accepted_at=(
            ensure_utc(negotiation.accepted_at) if negotiation.accepted_at else None
        ),
        offers=[
            NegotiationOfferOut(
                id=offer.id,
                negotiation_id=offer.negotiation_id,
                offered_by_user_id=offer.offered_by_user_id,
                offer_number=offer.offer_number,
                start_at=ensure_utc(offer.start_at),
                end_at=ensure_utc(offer.end_at),
                daily_rate_paise=offer.daily_rate_paise,
                total_rental_paise=offer.total_rental_paise,
                security_deposit_paise=offer.security_deposit_paise,
                pickup_mode=FulfillmentMode(offer.pickup_mode),
                return_mode=FulfillmentMode(offer.return_mode),
                pickup_delivery_fee_paise=offer.pickup_delivery_fee_paise,
                return_delivery_fee_paise=offer.return_delivery_fee_paise,
                terms_note=offer.terms_note,
                status=OfferStatus(offer.status),
                expires_at=ensure_utc(offer.expires_at),
                created_at=ensure_utc(offer.created_at),
            )
            for offer in negotiation.offers
        ],
        messages=[
            NegotiationMessageOut(
                id=msg.id,
                negotiation_id=msg.negotiation_id,
                sender_id=msg.sender_id,
                offer_id=msg.offer_id,
                message_text=msg.message_text,
                created_at=ensure_utc(msg.created_at),
            )
            for msg in negotiation.messages
        ],
        created_at=ensure_utc(negotiation.created_at),
        updated_at=ensure_utc(negotiation.updated_at),
    )


def _load_negotiation_for_participant(
    db: Session,
    *,
    negotiation_id: UUID,
    user_id: UUID,
    for_update: bool = False,
) -> RentalNegotiation:
    stmt = (
        select(RentalNegotiation)
        .execution_options(populate_existing=True)
        .options(
            selectinload(RentalNegotiation.item),
            selectinload(RentalNegotiation.owner).selectinload(User.profile),
            selectinload(RentalNegotiation.renter).selectinload(User.profile),
            selectinload(RentalNegotiation.offers),
            selectinload(RentalNegotiation.messages),
        )
        .where(RentalNegotiation.id == negotiation_id)
    )
    if for_update:
        stmt = stmt.with_for_update()

    neg = db.scalar(stmt)
    if neg is None:
        raise AnytimeError(
            code="NEGOTIATION_NOT_FOUND",
            message="Rental request was not found.",
            status_code=404,
        )
    if user_id not in (neg.owner_id, neg.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="You do not have access to this private negotiation.",
            status_code=403,
        )
    return neg


def create_rental_request(
    db: Session,
    *,
    renter_id: UUID,
    payload: RentalRequestCreate,
    settings: Settings,
) -> NegotiationOut:
    """Create a rental negotiation request and initial immutable offer."""
    item = db.scalar(select(Item).where(Item.id == payload.item_id))
    if item is None or not item.is_active:
        raise AnytimeError(
            code="ITEM_UNAVAILABLE",
            message="Rental item was not found or is currently inactive.",
            status_code=404,
        )
    if item.owner_id == renter_id:
        raise AnytimeError(
            code="SELF_NEGOTIATION_FORBIDDEN",
            message="Owners cannot request or negotiate rentals on their own listings.",
            status_code=400,
        )

    _validate_fulfillment_modes(
        item,
        pickup_mode=payload.pickup_mode,
        return_mode=payload.return_mode,
    )

    if _has_availability_conflict(
        db,
        item_id=item.id,
        start_at=payload.start_at,
        end_at=payload.end_at,
    ):
        raise AnytimeError(
            code="AVAILABILITY_CONFLICT",
            message="Selected rental window overlaps with an unavailable block.",
            status_code=409,
        )

    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=settings.negotiation_expiry_hours)
    daily_rate = payload.proposed_daily_rate_paise or item.daily_rate_paise
    deposit = (
        payload.proposed_deposit_paise
        if payload.proposed_deposit_paise is not None
        else item.security_deposit_paise
    )
    start_utc = ensure_utc(payload.start_at)
    end_utc = ensure_utc(payload.end_at)
    total_paise = _compute_rental_total_paise(
        start_at=start_utc,
        end_at=end_utc,
        daily_rate_paise=daily_rate,
    )
    quote = calculate_delivery_quote(
        db,
        item=item,
        pickup_mode=payload.pickup_mode,
        return_mode=payload.return_mode,
        delivery_lat=payload.delivery_latitude,
        delivery_lng=payload.delivery_longitude,
    )

    negotiation = RentalNegotiation(
        item_id=item.id,
        owner_id=item.owner_id,
        renter_id=renter_id,
        status=NegotiationStatus.REQUESTED.value,
        expires_at=expires_at,
    )
    db.add(negotiation)
    db.flush()

    initial_offer = NegotiationOffer(
        negotiation_id=negotiation.id,
        offered_by_user_id=renter_id,
        offer_number=1,
        start_at=start_utc,
        end_at=end_utc,
        daily_rate_paise=daily_rate,
        total_rental_paise=total_paise,
        security_deposit_paise=deposit,
        pickup_mode=payload.pickup_mode.value,
        return_mode=payload.return_mode.value,
        pickup_delivery_fee_paise=quote.pickup_delivery_fee_paise,
        return_delivery_fee_paise=quote.return_delivery_fee_paise,
        delivery_address=payload.delivery_address,
        delivery_latitude=payload.delivery_latitude,
        delivery_longitude=payload.delivery_longitude,
        terms_note=payload.terms_note,
        status=OfferStatus.PENDING.value,
        expires_at=expires_at,
    )
    db.add(initial_offer)
    db.flush()
    negotiation.current_offer_id = initial_offer.id

    if payload.initial_message:
        db.add(
            NegotiationMessage(
                negotiation_id=negotiation.id,
                sender_id=renter_id,
                offer_id=initial_offer.id,
                message_text=payload.initial_message.strip(),
            )
        )

    create_notification(
        db,
        user_id=item.owner_id,
        category=NotificationCategory.RENTAL_REQUEST,
        title="New Rental Request",
        body=f"You received a rental request for {item.title}.",
        entity_type="negotiation",
        entity_id=str(negotiation.id),
        dedupe_key=f"neg_req:{negotiation.id}",
    )
    db.commit()
    return serialize_negotiation(
        _load_negotiation_for_participant(
            db, negotiation_id=negotiation.id, user_id=renter_id
        )
    )


def list_negotiations(
    db: Session,
    *,
    user_id: UUID,
    direction: str = "all",
) -> list[NegotiationOut]:
    """List incoming (owner) and/or outgoing (renter) negotiations."""
    stmt = select(RentalNegotiation).options(
        selectinload(RentalNegotiation.item),
        selectinload(RentalNegotiation.owner).selectinload(User.profile),
        selectinload(RentalNegotiation.renter).selectinload(User.profile),
        selectinload(RentalNegotiation.offers),
        selectinload(RentalNegotiation.messages),
    )

    if direction == "incoming":
        stmt = stmt.where(RentalNegotiation.owner_id == user_id)
    elif direction == "outgoing":
        stmt = stmt.where(RentalNegotiation.renter_id == user_id)
    else:
        stmt = stmt.where(
            (RentalNegotiation.owner_id == user_id)
            | (RentalNegotiation.renter_id == user_id)
        )

    stmt = stmt.order_by(RentalNegotiation.updated_at.desc())
    negotiations = list(db.scalars(stmt).all())
    any_expired = False
    for neg in negotiations:
        if _expire_if_elapsed(db, neg):
            any_expired = True
    if any_expired:
        db.commit()

    return [serialize_negotiation(neg) for neg in negotiations]


def get_negotiation_detail(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
) -> NegotiationOut:
    """Retrieve a single negotiation thread for an authorized participant."""
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id
    )
    if _expire_if_elapsed(db, neg):
        db.commit()
    return serialize_negotiation(neg)


def add_negotiation_message(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
    message_text: str,
) -> NegotiationMessageOut:
    """Append a discussion message to an active negotiation."""
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id
    )
    if _expire_if_elapsed(db, neg):
        db.commit()
        raise AnytimeError(
            code="NEGOTIATION_EXPIRED",
            message="This negotiation has expired.",
            status_code=400,
        )
    if neg.status in (
        NegotiationStatus.REJECTED.value,
        NegotiationStatus.CANCELLED.value,
        NegotiationStatus.EXPIRED.value,
    ):
        raise AnytimeError(
            code="NEGOTIATION_CLOSED",
            message="Cannot send messages on a closed negotiation.",
            status_code=409,
        )

    msg = NegotiationMessage(
        negotiation_id=neg.id,
        sender_id=user_id,
        offer_id=neg.current_offer_id,
        message_text=message_text.strip(),
    )
    db.add(msg)
    counterparty_id = neg.renter_id if user_id == neg.owner_id else neg.owner_id
    create_notification(
        db,
        user_id=counterparty_id,
        category=NotificationCategory.NEGOTIATION,
        title="New Negotiation Message",
        body="A counterparty sent a new message in your rental negotiation.",
        entity_type="negotiation",
        entity_id=str(neg.id),
    )
    db.commit()
    db.refresh(msg)
    return NegotiationMessageOut(
        id=msg.id,
        negotiation_id=msg.negotiation_id,
        sender_id=msg.sender_id,
        offer_id=msg.offer_id,
        message_text=msg.message_text,
        created_at=ensure_utc(msg.created_at),
    )


def submit_counter_offer(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
    payload: CounterOfferCreate,
    settings: Settings,
) -> NegotiationOut:
    """Create a new immutable counter-offer, superseding the prior pending offer."""
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id, for_update=True
    )
    if _expire_if_elapsed(db, neg):
        db.commit()
        raise AnytimeError(
            code="NEGOTIATION_EXPIRED",
            message="Negotiation has expired and cannot receive counter-offers.",
            status_code=400,
        )
    if neg.status not in (
        NegotiationStatus.REQUESTED.value,
        NegotiationStatus.NEGOTIATING.value,
    ):
        raise AnytimeError(
            code="NEGOTIATION_CLOSED",
            message=f"Cannot counter-offer when negotiation status is {neg.status}.",
            status_code=409,
        )

    current_offer = next(
        (o for o in neg.offers if o.id == neg.current_offer_id),
        None,
    )
    if current_offer is None or current_offer.status != OfferStatus.PENDING.value:
        raise AnytimeError(
            code="NO_PENDING_OFFER",
            message="No pending offer exists to counter.",
            status_code=409,
        )
    if current_offer.offered_by_user_id == user_id:
        raise AnytimeError(
            code="WAIT_FOR_COUNTERPARTY",
            message="Wait for the other party to respond before sending another offer.",
            status_code=409,
        )

    _validate_fulfillment_modes(
        neg.item,
        pickup_mode=payload.pickup_mode,
        return_mode=payload.return_mode,
    )

    start_utc = ensure_utc(payload.start_at or current_offer.start_at)
    end_utc = ensure_utc(payload.end_at or current_offer.end_at)
    if _has_availability_conflict(
        db,
        item_id=neg.item_id,
        start_at=start_utc,
        end_at=end_utc,
    ):
        raise AnytimeError(
            code="AVAILABILITY_CONFLICT",
            message="Counter-offer dates conflict with an unavailable block.",
            status_code=409,
        )

    now = datetime.now(UTC)
    new_expiry = now + timedelta(hours=settings.negotiation_expiry_hours)
    current_offer.status = OfferStatus.SUPERSEDED.value
    next_offer_number = max((o.offer_number for o in neg.offers), default=0) + 1
    total_paise = _compute_rental_total_paise(
        start_at=start_utc,
        end_at=end_utc,
        daily_rate_paise=payload.daily_rate_paise,
    )
    delivery_address = (
        payload.delivery_address
        if payload.delivery_address is not None
        else current_offer.delivery_address
    )
    delivery_lat = (
        payload.delivery_latitude
        if payload.delivery_latitude is not None
        else current_offer.delivery_latitude
    )
    delivery_lng = (
        payload.delivery_longitude
        if payload.delivery_longitude is not None
        else current_offer.delivery_longitude
    )
    quote = calculate_delivery_quote(
        db,
        item=neg.item,
        pickup_mode=payload.pickup_mode,
        return_mode=payload.return_mode,
        delivery_lat=delivery_lat,
        delivery_lng=delivery_lng,
    )

    new_offer = NegotiationOffer(
        negotiation_id=neg.id,
        offered_by_user_id=user_id,
        offer_number=next_offer_number,
        start_at=start_utc,
        end_at=end_utc,
        daily_rate_paise=payload.daily_rate_paise,
        total_rental_paise=total_paise,
        security_deposit_paise=payload.security_deposit_paise,
        pickup_mode=payload.pickup_mode.value,
        return_mode=payload.return_mode.value,
        pickup_delivery_fee_paise=quote.pickup_delivery_fee_paise,
        return_delivery_fee_paise=quote.return_delivery_fee_paise,
        delivery_address=delivery_address,
        delivery_latitude=delivery_lat,
        delivery_longitude=delivery_lng,
        terms_note=payload.terms_note,
        status=OfferStatus.PENDING.value,
        expires_at=new_expiry,
    )
    db.add(new_offer)
    db.flush()

    neg.current_offer_id = new_offer.id
    neg.status = NegotiationStatus.NEGOTIATING.value
    neg.expires_at = new_expiry

    if payload.message_text:
        db.add(
            NegotiationMessage(
                negotiation_id=neg.id,
                sender_id=user_id,
                offer_id=new_offer.id,
                message_text=payload.message_text.strip(),
            )
        )

    counterparty_id = neg.renter_id if user_id == neg.owner_id else neg.owner_id
    create_notification(
        db,
        user_id=counterparty_id,
        category=NotificationCategory.NEGOTIATION,
        title="Counter-Offer Received",
        body=(
            f"Offer #{new_offer.offer_number} submitted for "
            f"{neg.item.title if neg.item else 'rental item'}."
        ),
        entity_type="negotiation",
        entity_id=str(neg.id),
        dedupe_key=f"neg_offer:{new_offer.id}",
    )
    db.commit()
    return serialize_negotiation(
        _load_negotiation_for_participant(db, negotiation_id=neg.id, user_id=user_id)
    )


def reject_negotiation(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
    reason: str | None,
) -> NegotiationOut:
    """Reject a pending rental request or counter-offer."""
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id, for_update=True
    )
    if _expire_if_elapsed(db, neg):
        db.commit()
        raise AnytimeError(
            code="NEGOTIATION_EXPIRED",
            message="Negotiation has already expired.",
            status_code=400,
        )
    if neg.status not in (
        NegotiationStatus.REQUESTED.value,
        NegotiationStatus.NEGOTIATING.value,
    ):
        raise AnytimeError(
            code="NEGOTIATION_CLOSED",
            message=f"Negotiation in status {neg.status} cannot be rejected.",
            status_code=409,
        )

    for offer in neg.offers:
        if offer.status == OfferStatus.PENDING.value:
            offer.status = OfferStatus.REJECTED.value

    neg.status = NegotiationStatus.REJECTED.value
    if reason:
        db.add(
            NegotiationMessage(
                negotiation_id=neg.id,
                sender_id=user_id,
                offer_id=neg.current_offer_id,
                message_text=f"[Rejected] {reason.strip()}",
            )
        )
    counterparty_id = neg.renter_id if user_id == neg.owner_id else neg.owner_id
    create_notification(
        db,
        user_id=counterparty_id,
        category=NotificationCategory.NEGOTIATION,
        title="Negotiation Declined",
        body=f"Negotiation on {neg.item.title if neg.item else 'rental item'} was declined.",
        entity_type="negotiation",
        entity_id=str(neg.id),
        dedupe_key=f"neg_rej:{neg.id}",
    )
    db.commit()
    return serialize_negotiation(
        _load_negotiation_for_participant(db, negotiation_id=neg.id, user_id=user_id)
    )


def cancel_negotiation(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
) -> NegotiationOut:
    """Cancel an unaccepted negotiation request (renter or participant before confirmation)."""
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id, for_update=True
    )
    if neg.status not in (
        NegotiationStatus.REQUESTED.value,
        NegotiationStatus.NEGOTIATING.value,
    ):
        raise AnytimeError(
            code="NEGOTIATION_CLOSED",
            message=f"Negotiation in status {neg.status} cannot be cancelled.",
            status_code=409,
        )
    for offer in neg.offers:
        if offer.status == OfferStatus.PENDING.value:
            offer.status = OfferStatus.EXPIRED.value
    neg.status = NegotiationStatus.CANCELLED.value
    counterparty_id = neg.renter_id if user_id == neg.owner_id else neg.owner_id
    create_notification(
        db,
        user_id=counterparty_id,
        category=NotificationCategory.NEGOTIATION,
        title="Rental Request Cancelled",
        body=f"Negotiation on {neg.item.title if neg.item else 'rental item'} was cancelled.",
        entity_type="negotiation",
        entity_id=str(neg.id),
        dedupe_key=f"neg_can:{neg.id}",
    )
    db.commit()
    return serialize_negotiation(
        _load_negotiation_for_participant(db, negotiation_id=neg.id, user_id=user_id)
    )


def accept_and_confirm_negotiation(
    db: Session,
    *,
    user_id: UUID,
    negotiation_id: UUID,
    settings: Settings,
) -> ConfirmNegotiationResponse:
    """Atomically accept current offer, lock item availability, and issue Rental + Pass."""
    # Lock negotiation first to prevent duplicate confirmation on the same thread.
    neg = _load_negotiation_for_participant(
        db, negotiation_id=negotiation_id, user_id=user_id, for_update=True
    )

    if neg.confirmed_rental_id is not None or neg.status == NegotiationStatus.ACCEPTED.value:
        raise AnytimeError(
            code="ALREADY_CONFIRMED",
            message="This negotiation has already been confirmed into a rental.",
            status_code=409,
        )
    if _expire_if_elapsed(db, neg):
        db.commit()
        raise AnytimeError(
            code="OFFER_EXPIRED",
            message="Negotiation offer has expired.",
            status_code=400,
        )
    if neg.status not in (
        NegotiationStatus.REQUESTED.value,
        NegotiationStatus.NEGOTIATING.value,
    ):
        raise AnytimeError(
            code="NEGOTIATION_CLOSED",
            message=f"Cannot accept negotiation in status {neg.status}.",
            status_code=409,
        )

    current_offer = next(
        (o for o in neg.offers if o.id == neg.current_offer_id),
        None,
    )
    if current_offer is None or current_offer.status != OfferStatus.PENDING.value:
        raise AnytimeError(
            code="NO_PENDING_OFFER",
            message="No pending offer exists to accept.",
            status_code=409,
        )
    if current_offer.offered_by_user_id == user_id:
        raise AnytimeError(
            code="CANNOT_ACCEPT_OWN_OFFER",
            message="Only the counterparty can accept the pending offer.",
            status_code=403,
        )
    if ensure_utc(current_offer.expires_at) <= datetime.now(UTC):
        current_offer.status = OfferStatus.EXPIRED.value
        neg.status = NegotiationStatus.EXPIRED.value
        db.commit()
        raise AnytimeError(
            code="OFFER_EXPIRED",
            message="Offer has expired.",
            status_code=400,
        )

    # Acquire row lock on Item to serialize concurrent rental confirmations on the same item.
    item = db.scalar(select(Item).where(Item.id == neg.item_id).with_for_update())
    if item is None or not item.is_active:
        raise AnytimeError(
            code="ITEM_UNAVAILABLE",
            message="Rental item is no longer active.",
            status_code=409,
        )

    if _has_availability_conflict(
        db,
        item_id=item.id,
        start_at=current_offer.start_at,
        end_at=current_offer.end_at,
    ):
        raise AnytimeError(
            code="AVAILABILITY_CONFLICT",
            message="Item dates were booked or blocked before confirmation completed.",
            status_code=409,
        )

    now = datetime.now(UTC)
    rental, pass_token = create_confirmed_rental_in_tx(
        db,
        negotiation=neg,
        offer=current_offer,
        item=item,
        actor_id=user_id,
        settings=settings,
    )

    current_offer.status = OfferStatus.ACCEPTED.value
    neg.status = NegotiationStatus.ACCEPTED.value
    neg.accepted_at = now
    neg.confirmed_rental_id = rental.id

    for uid in (rental.owner_id, rental.renter_id):
        create_notification(
            db,
            user_id=uid,
            category=NotificationCategory.RENTAL_CONFIRMED,
            title=f"Rental Confirmed ({rental.rental_code})",
            body=f"Rental {rental.rental_code} is confirmed with a Digital Rental Pass.",
            entity_type="rental",
            entity_id=str(rental.id),
            dedupe_key=f"rnt_conf:{rental.id}:{uid}",
        )

    db.commit()
    loaded_rental = load_rental_for_participant(
        db, rental_id=rental.id, user_id=user_id
    )
    return ConfirmNegotiationResponse(
        rental=serialize_rental(loaded_rental),
        rental_pass_token=pass_token,
    )
