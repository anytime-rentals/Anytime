from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_current_auth_context
from app.database import get_db
from app.modules.notifications.service import (
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from app.schemas import NotificationFeedOut, NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationFeedOut)
def get_notifications(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> NotificationFeedOut:
    """Fetch authenticated user's notifications and unread count."""
    return list_user_notifications(
        db,
        auth_ctx=auth_ctx,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
def post_mark_notification_read(
    notification_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationOut:
    """Mark one notification read."""
    return mark_notification_read(
        db, auth_ctx=auth_ctx, notification_id=notification_id
    )


@router.post("/read-all")
def post_mark_all_notifications_read(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    """Mark all unread notifications read."""
    count = mark_all_notifications_read(db, auth_ctx=auth_ctx)
    return {"marked_read": count}
