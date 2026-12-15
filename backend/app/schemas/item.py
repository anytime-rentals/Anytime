from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.core.enums import AvailabilityBlockReason, ItemMediaType


class ItemMediaUploadOut(BaseModel):
    """Uploaded catalog listing image stored in private object storage."""

    object_key: str
    media_url: str
    media_type: ItemMediaType = ItemMediaType.IMAGE


class ItemMediaCreateRequest(BaseModel):
    """Attach image or video metadata to a rental listing."""

    media_url: str = Field(min_length=1, max_length=500)
    object_key: str | None = Field(default=None, max_length=255)
    media_type: ItemMediaType = ItemMediaType.IMAGE
    sort_order: int = Field(default=0, ge=0, le=100)


class ItemMediaOut(BaseModel):
    """Serialized listing media item."""

    id: UUID
    item_id: UUID
    media_url: str
    object_key: str | None = None
    media_type: ItemMediaType
    sort_order: int


class AvailabilityBlockCreateRequest(BaseModel):
    """Owner-configured unavailable window for a rental listing."""

    starts_at: datetime
    ends_at: datetime
    notes: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_window(self) -> "AvailabilityBlockCreateRequest":
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be strictly after starts_at.")
        return self


class AvailabilityBlockOut(BaseModel):
    """Serialized availability block."""

    id: UUID
    item_id: UUID
    starts_at: datetime
    ends_at: datetime
    reason: AvailabilityBlockReason
    notes: str | None = None


class ItemCreateRequest(BaseModel):
    """Create a rental-only item listing (self-pickup & self-return always enabled)."""

    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=4000)
    category: str = Field(default="Other Items", min_length=2, max_length=64)
    category_id: UUID | None = None
    subcategory_id: UUID | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    condition_summary: str = Field(min_length=3, max_length=255)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    hourly_rate_paise: int | None = Field(default=None, gt=0)
    daily_rate_paise: int = Field(gt=0)
    weekly_rate_paise: int | None = Field(default=None, gt=0)
    security_deposit_paise: int = Field(default=0, ge=0)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    city: str = Field(min_length=2, max_length=100)
    neighborhood: str | None = Field(default=None, max_length=100)
    pickup_address: str | None = Field(default=None, max_length=500)
    allows_self_pickup: Literal[True] = True
    allows_delivery_pickup: bool = False
    allows_self_return: Literal[True] = True
    allows_delivery_return: bool = False
    media: list[ItemMediaCreateRequest] = Field(default_factory=list, max_length=10)


class ItemUpdateRequest(BaseModel):
    """Update rental pricing, location, active flag, or optional delivery toggles."""

    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    category_id: UUID | None = None
    subcategory_id: UUID | None = None
    attributes: dict[str, Any] | None = None
    condition_summary: str | None = Field(default=None, min_length=3, max_length=255)
    hourly_rate_paise: int | None = Field(default=None, gt=0)
    daily_rate_paise: int | None = Field(default=None, gt=0)
    weekly_rate_paise: int | None = Field(default=None, gt=0)
    security_deposit_paise: int | None = Field(default=None, ge=0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    neighborhood: str | None = Field(default=None, max_length=100)
    pickup_address: str | None = Field(default=None, max_length=500)
    allows_self_pickup: Literal[True] | None = None
    allows_delivery_pickup: bool | None = None
    allows_self_return: Literal[True] | None = None
    allows_delivery_return: bool | None = None
    is_active: bool | None = None


class ItemOwnerOut(BaseModel):
    """Public owner summary attached to item listings."""

    id: UUID
    full_name: str
    city: str | None = None


class ItemOut(BaseModel):
    """Full rental item listing representation."""

    id: UUID
    owner_id: UUID
    owner: ItemOwnerOut
    title: str
    description: str
    category: str
    category_id: UUID | None = None
    subcategory_id: UUID | None = None
    subcategory_name: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    condition_summary: str
    currency: str
    hourly_rate_paise: int | None = None
    daily_rate_paise: int
    weekly_rate_paise: int | None = None
    security_deposit_paise: int
    latitude: float
    longitude: float
    city: str
    neighborhood: str | None = None
    # Populated strictly for owner/own-item management; always None in public discovery.
    pickup_address: str | None = None
    is_approximate_location: bool = True
    allows_self_pickup: bool
    allows_delivery_pickup: bool
    allows_self_return: bool
    allows_delivery_return: bool
    is_active: bool
    distance_km: float | None = None
    media: list[ItemMediaOut]
    availability_blocks: list[AvailabilityBlockOut]
    created_at: datetime
    updated_at: datetime


class ItemDiscoveryResponse(BaseModel):
    """Paginated nearby item discovery results."""

    items: list[ItemOut]
    total: int
