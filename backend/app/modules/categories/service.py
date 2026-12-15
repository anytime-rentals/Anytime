from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AnytimeError
from app.models import Category, Item
from app.schemas import (
    CategoryAttributeField,
    CategoryCreateRequest,
    CategoryOut,
    CategorySubOut,
    CategoryUpdateRequest,
)


def _normalize_slug(raw: str) -> str:
    cleaned = "-".join("".join(ch if ch.isalnum() else " " for ch in raw.lower()).split())
    if len(cleaned) < 2:
        raise AnytimeError(
            code="INVALID_CATEGORY_SLUG",
            message="Category slug must contain at least 2 alphanumeric characters.",
            status_code=422,
        )
    return cleaned[:80]


def _serialize_schema(raw: list[dict[str, Any]] | None) -> list[CategoryAttributeField]:
    fields: list[CategoryAttributeField] = []
    for entry in raw or []:
        if isinstance(entry, dict) and entry.get("key") and entry.get("label"):
            fields.append(CategoryAttributeField.model_validate(entry))
    return fields


def _count_active_items_by_category(db: Session) -> dict[UUID, int]:
    counts: dict[UUID, int] = {}
    for cat_id, cnt in db.execute(
        select(Item.category_id, func.count(Item.id))
        .where(Item.is_active.is_(True), Item.category_id.is_not(None))
        .group_by(Item.category_id)
    ).all():
        if cat_id is not None:
            counts[cat_id] = int(cnt)
    for sub_id, cnt in db.execute(
        select(Item.subcategory_id, func.count(Item.id))
        .where(Item.is_active.is_(True), Item.subcategory_id.is_not(None))
        .group_by(Item.subcategory_id)
    ).all():
        if sub_id is not None:
            counts[sub_id] = counts.get(sub_id, 0) + int(cnt)
    return counts


def serialize_category(
    cat: Category,
    *,
    counts: dict[UUID, int] | None = None,
    include_inactive: bool = False,
) -> CategoryOut:
    """Serialize hierarchical Category node with nested subcategories."""
    count_map = counts or {}
    sub_nodes = [
        CategorySubOut(
            id=sub.id,
            parent_id=sub.parent_id,
            slug=sub.slug,
            name=sub.name,
            description=sub.description,
            icon_name=sub.icon_name,
            image_url=sub.image_url,
            attribute_schema=_serialize_schema(sub.attribute_schema_json),
            sort_order=sub.sort_order,
            is_active=sub.is_active,
            item_count=count_map.get(sub.id, 0),
        )
        for sub in cat.subcategories
        if include_inactive or sub.is_active
    ]
    return CategoryOut(
        id=cat.id,
        parent_id=cat.parent_id,
        slug=cat.slug,
        name=cat.name,
        description=cat.description,
        icon_name=cat.icon_name,
        image_url=cat.image_url,
        attribute_schema=_serialize_schema(cat.attribute_schema_json),
        sort_order=cat.sort_order,
        is_active=cat.is_active,
        item_count=count_map.get(cat.id, 0),
        subcategories=sub_nodes,
    )


def list_public_categories(db: Session) -> list[CategoryOut]:
    """Return active hierarchical categories ordered by sort_order."""
    counts = _count_active_items_by_category(db)
    roots = list(
        db.scalars(
            select(Category)
            .options(selectinload(Category.subcategories))
            .where(Category.parent_id.is_(None), Category.is_active.is_(True))
            .order_by(Category.sort_order.asc(), Category.name.asc())
        ).all()
    )
    return [serialize_category(cat, counts=counts, include_inactive=False) for cat in roots]


def get_public_category(db: Session, *, category_id: UUID) -> CategoryOut:
    """Return single category or subcategory details."""
    counts = _count_active_items_by_category(db)
    cat = db.scalar(
        select(Category)
        .options(selectinload(Category.subcategories))
        .where(Category.id == category_id)
    )
    if cat is None or not cat.is_active:
        raise AnytimeError(
            code="CATEGORY_NOT_FOUND",
            message="Category was not found.",
            status_code=404,
        )
    return serialize_category(cat, counts=counts, include_inactive=False)


def admin_list_categories(db: Session) -> list[CategoryOut]:
    """Return all top-level categories and nested subcategories for Admin CRUD."""
    counts = _count_active_items_by_category(db)
    roots = list(
        db.scalars(
            select(Category)
            .options(selectinload(Category.subcategories))
            .where(Category.parent_id.is_(None))
            .order_by(Category.sort_order.asc(), Category.name.asc())
        ).all()
    )
    return [serialize_category(cat, counts=counts, include_inactive=True) for cat in roots]


def admin_create_category(db: Session, *, payload: CategoryCreateRequest) -> CategoryOut:
    """Create a new main category or subcategory."""
    slug = _normalize_slug(payload.slug)
    existing = db.scalar(
        select(Category).where(
            or_(Category.slug == slug, func.lower(Category.name) == payload.name.strip().lower())
        )
    )
    if existing is not None:
        raise AnytimeError(
            code="CATEGORY_EXISTS",
            message=f"Category '{payload.name.strip()}' or slug '{slug}' already exists.",
            status_code=409,
        )

    if payload.parent_id is not None:
        parent = db.get(Category, payload.parent_id)
        if parent is None:
            raise AnytimeError(
                code="PARENT_CATEGORY_NOT_FOUND",
                message="Parent category was not found.",
                status_code=404,
            )
        if parent.parent_id is not None:
            raise AnytimeError(
                code="CATEGORY_DEPTH_EXCEEDED",
                message="Subcategories can only be nested one level under a main category.",
                status_code=422,
            )

    cat = Category(
        parent_id=payload.parent_id,
        slug=slug,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        icon_name=payload.icon_name.strip(),
        image_url=payload.image_url.strip() if payload.image_url else None,
        attribute_schema_json=payload.attribute_schema,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(cat)
    db.commit()
    loaded = db.scalar(
        select(Category).options(selectinload(Category.subcategories)).where(Category.id == cat.id)
    )
    return serialize_category(loaded or cat, include_inactive=True)


def admin_update_category(
    db: Session, *, category_id: UUID, payload: CategoryUpdateRequest
) -> CategoryOut:
    """Update category properties, visibility, or attribute definitions."""
    cat = db.scalar(
        select(Category)
        .options(selectinload(Category.subcategories))
        .where(Category.id == category_id)
    )
    if cat is None:
        raise AnytimeError(
            code="CATEGORY_NOT_FOUND",
            message="Category was not found.",
            status_code=404,
        )

    if payload.slug is not None:
        next_slug = _normalize_slug(payload.slug)
        clash = db.scalar(
            select(Category).where(Category.slug == next_slug, Category.id != category_id)
        )
        if clash is not None:
            raise AnytimeError(
                code="CATEGORY_EXISTS",
                message=f"Category slug '{next_slug}' already exists.",
                status_code=409,
            )
        cat.slug = next_slug

    if payload.parent_id is not None:
        if payload.parent_id == category_id:
            raise AnytimeError(
                code="INVALID_PARENT_CATEGORY",
                message="A category cannot be its own parent.",
                status_code=422,
            )
        parent = db.get(Category, payload.parent_id)
        if parent is None:
            raise AnytimeError(
                code="PARENT_CATEGORY_NOT_FOUND",
                message="Parent category was not found.",
                status_code=404,
            )
        cat.parent_id = payload.parent_id

    if payload.name is not None:
        cat.name = payload.name.strip()
    if payload.description is not None:
        cat.description = payload.description.strip() or None
    if payload.icon_name is not None:
        cat.icon_name = payload.icon_name.strip()
    if payload.image_url is not None:
        cat.image_url = payload.image_url.strip() or None
    if payload.attribute_schema is not None:
        cat.attribute_schema_json = payload.attribute_schema
    if payload.sort_order is not None:
        cat.sort_order = payload.sort_order
    if payload.is_active is not None:
        cat.is_active = payload.is_active

    db.commit()
    db.refresh(cat)
    loaded = db.scalar(
        select(Category)
        .options(selectinload(Category.subcategories))
        .where(Category.id == category_id)
    )
    return serialize_category(loaded or cat, include_inactive=True)
