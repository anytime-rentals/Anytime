from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.categories.service import get_public_category, list_public_categories
from app.schemas import CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def get_categories(
    db: Annotated[Session, Depends(get_db)],
) -> list[CategoryOut]:
    """List active marketplace categories and subcategories."""
    return list_public_categories(db)


@router.get("/{category_id}", response_model=CategoryOut)
def get_category_detail(
    category_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> CategoryOut:
    """Return single category detail, nested subcategories, and attribute schema."""
    return get_public_category(db, category_id=category_id)
