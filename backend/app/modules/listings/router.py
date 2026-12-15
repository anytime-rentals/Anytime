from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_roles
from app.core.enums import UserRole
from app.database import get_db
from app.modules.listings.service import (
    add_availability_block,
    add_item_media,
    create_item,
    delete_availability_block,
    delete_item_media,
    discover_items,
    get_item_detail,
    list_owner_items,
    update_item,
)
from app.schemas import (
    AvailabilityBlockCreateRequest,
    AvailabilityBlockOut,
    ItemCreateRequest,
    ItemDiscoveryResponse,
    ItemMediaCreateRequest,
    ItemMediaOut,
    ItemOut,
    ItemUpdateRequest,
)

router = APIRouter(prefix="/items", tags=["items"])


@router.get("", response_model=ItemDiscoveryResponse)
def get_items(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    min_daily_rate_paise: Annotated[int | None, Query(ge=0)] = None,
    max_daily_rate_paise: Annotated[int | None, Query(ge=0)] = None,
    delivery_pickup_only: Annotated[bool, Query()] = False,
    delivery_return_only: Annotated[bool, Query()] = False,
    lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    lng: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
    radius_km: Annotated[float | None, Query(gt=0, le=500)] = None,
    start_at: Annotated[datetime | None, Query()] = None,
    end_at: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ItemDiscoveryResponse:
    """Discover nearby rental items with availability and fulfillment filters."""
    return discover_items(
        db,
        q=q,
        city=city,
        category=category,
        min_daily_rate_paise=min_daily_rate_paise,
        max_daily_rate_paise=max_daily_rate_paise,
        delivery_pickup_only=delivery_pickup_only,
        delivery_return_only=delivery_return_only,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
        offset=offset,
    )


@router.get("/mine", response_model=list[ItemOut])
def get_my_items(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> list[ItemOut]:
    """List all rental items owned by the authenticated user."""
    return list_owner_items(db, owner_id=auth_ctx.user.id)


@router.post("", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
def post_item(
    payload: ItemCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> ItemOut:
    """Create a new rental-only listing (Owner role required)."""
    return create_item(db, owner_id=auth_ctx.user.id, payload=payload)


@router.get("/{item_id}", response_model=ItemOut)
def get_item(
    item_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> ItemOut:
    """Retrieve full rental item detail, media, and availability blocks."""
    return get_item_detail(db, item_id=item_id)


@router.patch("/{item_id}", response_model=ItemOut)
def patch_item(
    item_id: UUID,
    payload: ItemUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> ItemOut:
    """Update owner's rental listing."""
    return update_item(
        db,
        owner_id=auth_ctx.user.id,
        item_id=item_id,
        payload=payload,
    )


@router.post(
    "/{item_id}/media",
    response_model=ItemMediaOut,
    status_code=status.HTTP_201_CREATED,
)
def post_item_media(
    item_id: UUID,
    payload: ItemMediaCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> ItemMediaOut:
    """Attach media metadata to an owner's rental item."""
    return add_item_media(
        db,
        owner_id=auth_ctx.user.id,
        item_id=item_id,
        payload=payload,
    )


@router.delete("/{item_id}/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_item_media(
    item_id: UUID,
    media_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete media from an owner's rental item."""
    delete_item_media(
        db,
        owner_id=auth_ctx.user.id,
        item_id=item_id,
        media_id=media_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{item_id}/availability-blocks",
    response_model=AvailabilityBlockOut,
    status_code=status.HTTP_201_CREATED,
)
def post_availability_block(
    item_id: UUID,
    payload: AvailabilityBlockCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> AvailabilityBlockOut:
    """Block a date/time window for maintenance or owner use."""
    return add_availability_block(
        db,
        owner_id=auth_ctx.user.id,
        item_id=item_id,
        payload=payload,
    )


@router.delete(
    "/{item_id}/availability-blocks/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_availability_block(
    item_id: UUID,
    block_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Remove an owner availability block."""
    delete_availability_block(
        db,
        owner_id=auth_ctx.user.id,
        item_id=item_id,
        block_id=block_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
