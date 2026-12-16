from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.modules.evidence_disputes import get_storage_dep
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
    upload_listing_photo,
)
from app.schemas import (
    AvailabilityBlockCreateRequest,
    AvailabilityBlockOut,
    ItemCreateRequest,
    ItemDiscoveryResponse,
    ItemMediaCreateRequest,
    ItemMediaOut,
    ItemMediaUploadOut,
    ItemOut,
    ItemUpdateRequest,
)
from app.services.storage import StorageProviderProtocol

router = APIRouter(prefix="/items", tags=["items"])


@router.get("", response_model=ItemDiscoveryResponse)
def get_items(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    category_id: Annotated[UUID | None, Query()] = None,
    subcategory_id: Annotated[UUID | None, Query()] = None,
    min_daily_rate_paise: Annotated[int | None, Query(ge=0)] = None,
    max_daily_rate_paise: Annotated[int | None, Query(ge=0)] = None,
    delivery_pickup_only: Annotated[bool, Query()] = False,
    delivery_return_only: Annotated[bool, Query()] = False,
    lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    lng: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
    radius_km: Annotated[float | None, Query(gt=0, le=500)] = None,
    start_at: Annotated[datetime | None, Query()] = None,
    end_at: Annotated[datetime | None, Query()] = None,
    sort: Annotated[Literal["newest", "price_asc", "price_desc", "distance"], Query()] = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ItemDiscoveryResponse:
    """Discover nearby rental items with availability and fulfillment filters."""
    return discover_items(
        db,
        q=q,
        city=city,
        category=category,
        category_id=category_id,
        subcategory_id=subcategory_id,
        min_daily_rate_paise=min_daily_rate_paise,
        max_daily_rate_paise=max_daily_rate_paise,
        delivery_pickup_only=delivery_pickup_only,
        delivery_return_only=delivery_return_only,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        start_at=start_at,
        end_at=end_at,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/media/upload",
    response_model=ItemMediaUploadOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_upload_listing_photo(
    request: Request,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.OWNER))],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ItemMediaUploadOut:
    """Upload a real owner product photo to private MinIO/S3 object storage."""
    body = await request.body()
    content_type = request.headers.get("content-type", "image/jpeg")
    return upload_listing_photo(
        owner_id=auth_ctx.user.id,
        content=body,
        content_type=content_type,
        storage=storage,
        api_v1_prefix=settings.api_v1_prefix,
    )


@router.get("/media-content/{object_key:path}")
def get_listing_media_content(
    object_key: str,
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> Response:
    """Serve catalog listing photos from private MinIO/S3 storage safely."""
    normalized = object_key.lstrip("/")
    if not normalized.startswith("items/catalog/") or ".." in normalized:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only catalog listing photos can be served from this endpoint.",
            status_code=403,
        )
    obj = storage.get_object_bytes(object_key=normalized)
    if obj is None:
        raise AnytimeError(
            code="MEDIA_NOT_FOUND",
            message="Listing image was not found.",
            status_code=404,
        )
    content, content_type = obj
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=86400",
            "Cross-Origin-Resource-Policy": "cross-origin",
        },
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
