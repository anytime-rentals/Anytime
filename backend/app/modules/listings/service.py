import hashlib
import math
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import ensure_utc
from app.core.enums import (
    AvailabilityBlockReason,
    ItemMediaType,
    MembershipRoleScope,
)
from app.core.exceptions import AnytimeError
from app.models import Item, ItemAvailabilityBlock, ItemMedia, User
from app.modules.memberships.service import get_user_memberships_and_entitlements
from app.schemas import (
    AvailabilityBlockCreateRequest,
    AvailabilityBlockOut,
    ItemCreateRequest,
    ItemDiscoveryResponse,
    ItemMediaCreateRequest,
    ItemMediaOut,
    ItemOut,
    ItemOwnerOut,
    ItemUpdateRequest,
)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * earth_radius_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def serialize_media(media: ItemMedia) -> ItemMediaOut:
    """Serialize ItemMedia ORM instance."""
    return ItemMediaOut(
        id=media.id,
        item_id=media.item_id,
        media_url=media.media_url,
        object_key=media.object_key,
        media_type=ItemMediaType(media.media_type),
        sort_order=media.sort_order,
    )


def serialize_block(block: ItemAvailabilityBlock) -> AvailabilityBlockOut:
    """Serialize ItemAvailabilityBlock ORM instance."""
    return AvailabilityBlockOut(
        id=block.id,
        item_id=block.item_id,
        starts_at=ensure_utc(block.starts_at),
        ends_at=ensure_utc(block.ends_at),
        reason=AvailabilityBlockReason(block.reason),
        notes=block.notes,
    )


def approximate_coordinates(
    item_id: UUID, latitude: float, longitude: float
) -> tuple[float, float]:
    """Return a deterministic ~350-500m privacy-preserving area pin for public discovery."""
    digest = hashlib.sha256(item_id.bytes).digest()
    angle = (int.from_bytes(digest[:4], "big") / 0xFFFFFFFF) * 2.0 * math.pi
    radius_deg = 0.003 + (int.from_bytes(digest[4:8], "big") / 0xFFFFFFFF) * 0.0015
    approx_lat = max(-89.9, min(89.9, latitude + math.sin(angle) * radius_deg))
    cos_lat = max(0.2, math.cos(math.radians(latitude)))
    approx_lng = max(
        -179.9, min(179.9, longitude + (math.cos(angle) * radius_deg) / cos_lat)
    )
    return round(approx_lat, 5), round(approx_lng, 5)


def serialize_item(
    item: Item,
    *,
    distance_km: float | None = None,
    include_exact_location: bool = False,
) -> ItemOut:
    """Serialize Item ORM instance; mask exact address/coords in public discovery."""
    owner_profile = item.owner.profile if item.owner else None
    if include_exact_location:
        lat, lng = item.latitude, item.longitude
        pickup_addr = item.pickup_address
    else:
        lat, lng = approximate_coordinates(item.id, item.latitude, item.longitude)
        pickup_addr = None

    return ItemOut(
        id=item.id,
        owner_id=item.owner_id,
        owner=ItemOwnerOut(
            id=item.owner_id,
            full_name=owner_profile.full_name if owner_profile else "Owner",
            city=owner_profile.city if owner_profile else None,
        ),
        title=item.title,
        description=item.description,
        category=item.category,
        condition_summary=item.condition_summary,
        currency=item.currency,
        hourly_rate_paise=item.hourly_rate_paise,
        daily_rate_paise=item.daily_rate_paise,
        weekly_rate_paise=item.weekly_rate_paise,
        security_deposit_paise=item.security_deposit_paise,
        latitude=lat,
        longitude=lng,
        city=item.city,
        neighborhood=item.neighborhood,
        pickup_address=pickup_addr,
        is_approximate_location=not include_exact_location,
        allows_self_pickup=item.allows_self_pickup,
        allows_delivery_pickup=item.allows_delivery_pickup,
        allows_self_return=item.allows_self_return,
        allows_delivery_return=item.allows_delivery_return,
        is_active=item.is_active,
        distance_km=round(distance_km, 2) if distance_km is not None else None,
        media=[serialize_media(m) for m in item.media_items],
        availability_blocks=[serialize_block(b) for b in item.availability_blocks],
        created_at=ensure_utc(item.created_at),
        updated_at=ensure_utc(item.updated_at),
    )


def _load_item_or_404(db: Session, item_id: UUID) -> Item:
    item = db.scalar(
        select(Item)
        .options(
            selectinload(Item.owner).selectinload(User.profile),
            selectinload(Item.media_items),
            selectinload(Item.availability_blocks),
        )
        .where(Item.id == item_id)
    )
    if item is None:
        raise AnytimeError(
            code="ITEM_NOT_FOUND",
            message="Rental item was not found.",
            status_code=404,
        )
    return item


def _require_owner(item: Item, user_id: UUID) -> None:
    if item.owner_id != user_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the item owner can modify this listing.",
            status_code=403,
        )


def _enforce_owner_listing_limit(db: Session, owner_id: UUID) -> None:
    memberships = get_user_memberships_and_entitlements(db, owner_id)
    owner_entitlements = memberships.entitlements_by_scope.get(MembershipRoleScope.OWNER)
    raw_limit = (
        owner_entitlements.entitlements.get("max_active_listings")
        if owner_entitlements
        else None
    )
    if isinstance(raw_limit, int):
        active_count = len(
            db.scalars(
                select(Item.id).where(Item.owner_id == owner_id, Item.is_active.is_(True))
            ).all()
        )
        if active_count >= raw_limit:
            raise AnytimeError(
                code="LISTING_LIMIT_REACHED",
                message=(
                    f"Active listing limit ({raw_limit}) reached for your current Owner plan."
                ),
                status_code=403,
                details={"max_active_listings": raw_limit, "active_listings": active_count},
            )


def create_item(db: Session, *, owner_id: UUID, payload: ItemCreateRequest) -> ItemOut:
    """Create a rental-only item listing respecting Owner membership entitlements."""
    _enforce_owner_listing_limit(db, owner_id)

    item = Item(
        owner_id=owner_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        condition_summary=payload.condition_summary.strip(),
        currency=payload.currency.upper(),
        hourly_rate_paise=payload.hourly_rate_paise,
        daily_rate_paise=payload.daily_rate_paise,
        weekly_rate_paise=payload.weekly_rate_paise,
        security_deposit_paise=payload.security_deposit_paise,
        latitude=payload.latitude,
        longitude=payload.longitude,
        city=payload.city.strip(),
        neighborhood=payload.neighborhood.strip() if payload.neighborhood else None,
        pickup_address=payload.pickup_address.strip() if payload.pickup_address else None,
        allows_self_pickup=True,
        allows_delivery_pickup=payload.allows_delivery_pickup,
        allows_self_return=True,
        allows_delivery_return=payload.allows_delivery_return,
        is_active=True,
    )
    db.add(item)
    db.flush()

    for idx, media_req in enumerate(payload.media):
        db.add(
            ItemMedia(
                item_id=item.id,
                media_url=media_req.media_url,
                object_key=media_req.object_key,
                media_type=media_req.media_type.value,
                sort_order=media_req.sort_order or idx,
            )
        )

    db.commit()
    return serialize_item(_load_item_or_404(db, item.id), include_exact_location=True)


def list_owner_items(db: Session, *, owner_id: UUID) -> list[ItemOut]:
    """Return all listings (active and paused) owned by the current user."""
    items = list(
        db.scalars(
            select(Item)
            .options(
                selectinload(Item.owner).selectinload(User.profile),
                selectinload(Item.media_items),
                selectinload(Item.availability_blocks),
            )
            .where(Item.owner_id == owner_id)
            .order_by(Item.created_at.desc())
        ).all()
    )
    return [serialize_item(item, include_exact_location=True) for item in items]


def get_item_detail(db: Session, *, item_id: UUID) -> ItemOut:
    """Return detailed rental item view."""
    return serialize_item(_load_item_or_404(db, item_id))


def update_item(
    db: Session,
    *,
    owner_id: UUID,
    item_id: UUID,
    payload: ItemUpdateRequest,
) -> ItemOut:
    """Update owner listing while preserving self-pickup/self-return invariants."""
    item = _load_item_or_404(db, item_id)
    _require_owner(item, owner_id)

    if payload.is_active is True and not item.is_active:
        _enforce_owner_listing_limit(db, owner_id)

    for field in (
        "title",
        "description",
        "category",
        "condition_summary",
        "hourly_rate_paise",
        "daily_rate_paise",
        "weekly_rate_paise",
        "security_deposit_paise",
        "latitude",
        "longitude",
        "city",
        "neighborhood",
        "pickup_address",
        "allows_delivery_pickup",
        "allows_delivery_return",
        "is_active",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(item, field, value.strip() if isinstance(value, str) else value)

    # Permanent product invariant: self-pickup & self-return always stay True.
    item.allows_self_pickup = True
    item.allows_self_return = True

    db.commit()
    return serialize_item(_load_item_or_404(db, item.id), include_exact_location=True)


def add_item_media(
    db: Session,
    *,
    owner_id: UUID,
    item_id: UUID,
    payload: ItemMediaCreateRequest,
) -> ItemMediaOut:
    """Attach media metadata to an owner's listing."""
    item = _load_item_or_404(db, item_id)
    _require_owner(item, owner_id)

    media = ItemMedia(
        item_id=item.id,
        media_url=payload.media_url,
        object_key=payload.object_key,
        media_type=payload.media_type.value,
        sort_order=payload.sort_order,
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return serialize_media(media)


def delete_item_media(
    db: Session,
    *,
    owner_id: UUID,
    item_id: UUID,
    media_id: UUID,
) -> None:
    """Remove media item owned by the listing owner."""
    item = _load_item_or_404(db, item_id)
    _require_owner(item, owner_id)

    media = db.scalar(
        select(ItemMedia).where(ItemMedia.id == media_id, ItemMedia.item_id == item.id)
    )
    if media is None:
        raise AnytimeError(
            code="MEDIA_NOT_FOUND",
            message="Listing media item was not found.",
            status_code=404,
        )
    db.delete(media)
    db.commit()


def add_availability_block(
    db: Session,
    *,
    owner_id: UUID,
    item_id: UUID,
    payload: AvailabilityBlockCreateRequest,
) -> AvailabilityBlockOut:
    """Add a non-overlapping owner availability block."""
    item = _load_item_or_404(db, item_id)
    _require_owner(item, owner_id)

    req_start = ensure_utc(payload.starts_at)
    req_end = ensure_utc(payload.ends_at)
    for existing in item.availability_blocks:
        if (
            ensure_utc(existing.starts_at) < req_end
            and ensure_utc(existing.ends_at) > req_start
        ):
            raise AnytimeError(
                code="AVAILABILITY_CONFLICT",
                message="Requested block overlaps with an existing unavailable window.",
                status_code=409,
            )

    block = ItemAvailabilityBlock(
        item_id=item.id,
        starts_at=req_start,
        ends_at=req_end,
        reason=AvailabilityBlockReason.OWNER_BLOCK.value,
        notes=payload.notes,
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return serialize_block(block)


def delete_availability_block(
    db: Session,
    *,
    owner_id: UUID,
    item_id: UUID,
    block_id: UUID,
) -> None:
    """Remove an owner-created availability block (confirmed rental blocks are protected)."""
    item = _load_item_or_404(db, item_id)
    _require_owner(item, owner_id)

    block = db.scalar(
        select(ItemAvailabilityBlock).where(
            ItemAvailabilityBlock.id == block_id,
            ItemAvailabilityBlock.item_id == item.id,
        )
    )
    if block is None:
        raise AnytimeError(
            code="BLOCK_NOT_FOUND",
            message="Availability block was not found.",
            status_code=404,
        )
    if block.reason == AvailabilityBlockReason.CONFIRMED_RENTAL.value:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Confirmed rental blocks cannot be deleted directly.",
            status_code=403,
        )
    db.delete(block)
    db.commit()


def discover_items(
    db: Session,
    *,
    q: str | None = None,
    city: str | None = None,
    category: str | None = None,
    min_daily_rate_paise: int | None = None,
    max_daily_rate_paise: int | None = None,
    delivery_pickup_only: bool = False,
    delivery_return_only: bool = False,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ItemDiscoveryResponse:
    """Search active rental items with availability window and geo-radius filtering."""
    if (lat is None) != (lng is None):
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="Both lat and lng must be provided together for nearby search.",
            status_code=422,
        )
    if (start_at is None) != (end_at is None):
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="Both start_at and end_at must be provided together.",
            status_code=422,
        )
    if start_at is not None and end_at is not None and end_at <= start_at:
        raise AnytimeError(
            code="VALIDATION_ERROR",
            message="end_at must be strictly after start_at.",
            status_code=422,
        )

    stmt = (
        select(Item)
        .options(
            selectinload(Item.owner).selectinload(User.profile),
            selectinload(Item.media_items),
            selectinload(Item.availability_blocks),
        )
        .where(Item.is_active.is_(True))
    )

    if city:
        stmt = stmt.where(Item.city.ilike(f"%{city.strip()}%"))
    if category:
        stmt = stmt.where(Item.category.ilike(category.strip()))
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(Item.title.ilike(pattern) | Item.description.ilike(pattern))
    if min_daily_rate_paise is not None:
        stmt = stmt.where(Item.daily_rate_paise >= min_daily_rate_paise)
    if max_daily_rate_paise is not None:
        stmt = stmt.where(Item.daily_rate_paise <= max_daily_rate_paise)
    if delivery_pickup_only:
        stmt = stmt.where(Item.allows_delivery_pickup.is_(True))
    if delivery_return_only:
        stmt = stmt.where(Item.allows_delivery_return.is_(True))

    stmt = stmt.order_by(Item.created_at.desc())
    candidates = list(db.scalars(stmt).all())

    results: list[tuple[Item, float | None]] = []
    req_start = ensure_utc(start_at) if start_at else None
    req_end = ensure_utc(end_at) if end_at else None

    for item in candidates:
        if req_start is not None and req_end is not None:
            has_conflict = any(
                ensure_utc(block.starts_at) < req_end
                and ensure_utc(block.ends_at) > req_start
                for block in item.availability_blocks
            )
            if has_conflict:
                continue

        distance: float | None = None
        if lat is not None and lng is not None:
            distance = haversine_km(lat, lng, item.latitude, item.longitude)
            if radius_km is not None and distance > radius_km:
                continue

        results.append((item, distance))

    if lat is not None and lng is not None:
        results.sort(key=lambda pair: pair[1] if pair[1] is not None else float("inf"))

    total = len(results)
    sliced = results[offset : offset + limit]
    return ItemDiscoveryResponse(
        items=[serialize_item(item, distance_km=dist) for item, dist in sliced],
        total=total,
    )
