from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryAttributeField(BaseModel):
    """Dynamic attribute definition attached to a marketplace category."""

    key: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=100)
    type: Literal["text", "number", "select", "boolean"] = "text"
    required: bool = False
    options: list[str] = Field(default_factory=list)
    placeholder: str | None = None
    unit: str | None = None


class CategorySubOut(BaseModel):
    """Serialized subcategory node."""

    id: UUID
    parent_id: UUID | None = None
    slug: str
    name: str
    description: str | None = None
    icon_name: str
    image_url: str | None = None
    attribute_schema: list[CategoryAttributeField] = Field(default_factory=list)
    sort_order: int
    is_active: bool
    item_count: int = 0


class CategoryOut(CategorySubOut):
    """Hierarchical category representation with nested subcategories."""

    subcategories: list[CategorySubOut] = Field(default_factory=list)


class CategoryCreateRequest(BaseModel):
    """Create a main category or subcategory (Admin only)."""

    parent_id: UUID | None = None
    slug: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    icon_name: str = Field(default="package", min_length=2, max_length=64)
    image_url: str | None = Field(default=None, max_length=500)
    attribute_schema: list[dict[str, Any]] = Field(default_factory=list)
    sort_order: int = Field(default=0, ge=0, le=1000)
    is_active: bool = True


class CategoryUpdateRequest(BaseModel):
    """Update category metadata, hierarchy parent, attributes, or visibility (Admin only)."""

    parent_id: UUID | None = None
    slug: str | None = Field(default=None, min_length=2, max_length=80)
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    icon_name: str | None = Field(default=None, min_length=2, max_length=64)
    image_url: str | None = Field(default=None, max_length=500)
    attribute_schema: list[dict[str, Any]] | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None
