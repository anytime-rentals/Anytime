"""Unified notification feed, user preference filtering, deduplication, and retention."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import NotificationCategory
from app.core.exceptions import AnytimeError
from app.models import Notification, UserPreference
from app.schemas import NotificationFeedOut, NotificationOut

_CATEGORY_PREF_FIELD = {
    NotificationCategory.RENTAL_REQUEST: "notify_rentals",
    NotificationCategory.RENTAL_CONFIRMED: "notify_rentals",
    NotificationCategory.HANDOVER_COMPLETE: "notify_rentals",
    NotificationCategory.NEGOTIATION: "notify_negotiations",
    NotificationCategory.DELIVERY_ASSIGNMENT: "notify_delivery",
    NotificationCategory.PICKUP_UPDATE: "notify_delivery",
    NotificationCategory.RETURN_UPDATE: "notify_delivery",
    NotificationCategory.CHAT_MESSAGE: "notify_chat",
    NotificationCategory.REVIEW_REQUEST: "notify_reviews",
    NotificationCategory.VERIFICATION_STATUS: "notify_verifications",
    NotificationCategory.DISPUTE_UPDATE: "notify_disputes",
}


def _should_notify(db: Session, *, user_id: UUID, category: NotificationCategory) -> bool:
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if pref is None:
        return True
    if pref.quiet_mode_enabled:
        return False
    field = _CATEGORY_PREF_FIELD.get(category)
    return bool(getattr(pref, field, True)) if field else True


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    category: NotificationCategory,
    title: str,
    body: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    dedupe_key: str | None = None,
    retention_days: int = 90,
    commit: bool = False,
) -> Notification | None:
    """Safely record an authorized notification without leaking sensitive data."""
    if not _should_notify(db, user_id=user_id, category=category):
        return None
    if dedupe_key:
        existing = db.scalar(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.dedupe_key == dedupe_key,
            )
        )
        if existing is not None:
            return existing

    now = datetime.now(UTC)
    notif = Notification(
        user_id=user_id,
        category=category.value,
        title=title[:160],
        body=body[:500],
        entity_type=entity_type[:48] if entity_type else None,
        entity_id=entity_id[:64] if entity_id else None,
        dedupe_key=dedupe_key[:120] if dedupe_key else None,
        is_read=False,
        expires_at=now + timedelta(days=retention_days),
    )
    db.add(notif)
    if commit:
        db.commit()
        db.refresh(notif)
    return notif


def serialize_notification(notif: Notification) -> NotificationOut:
    return NotificationOut(
        id=notif.id,
        category=NotificationCategory(notif.category),
        title=notif.title,
        body=notif.body,
        entity_type=notif.entity_type,
        entity_id=notif.entity_id,
        is_read=notif.is_read,
        read_at=ensure_utc(notif.read_at) if notif.read_at else None,
        created_at=ensure_utc(notif.created_at),
    )


def list_user_notifications(
    db: Session,
    *,
    auth_ctx: AuthContext,
    unread_only: bool = False,
    limit: int = 40,
    offset: int = 0,
) -> NotificationFeedOut:
    """List strictly the authenticated user's notifications with unread badge count."""
    now = datetime.now(UTC)
    stmt = (
        select(Notification)
        .where(
            Notification.user_id == auth_ctx.user.id,
            (Notification.expires_at.is_(None) | (Notification.expires_at > now)),
        )
        .order_by(Notification.created_at.desc())
        .limit(min(max(limit, 1), 100))
        .offset(max(offset, 0))
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = list(db.scalars(stmt).all())

    unread_count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == auth_ctx.user.id,
                Notification.is_read.is_(False),
                (Notification.expires_at.is_(None) | (Notification.expires_at > now)),
            )
        )
        or 0
    )
    return NotificationFeedOut(
        unread_count=int(unread_count),
        items=[serialize_notification(n) for n in rows],
    )


def mark_notification_read(
    db: Session,
    *,
    auth_ctx: AuthContext,
    notification_id: UUID,
) -> NotificationOut:
    """Mark one caller-owned notification read (prevents IDOR)."""
    notif = db.scalar(select(Notification).where(Notification.id == notification_id))
    if notif is None or notif.user_id != auth_ctx.user.id:
        raise AnytimeError(
            code="NOTIFICATION_NOT_FOUND",
            message="Notification not found.",
            status_code=404,
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(notif)
    return serialize_notification(notif)


def mark_all_notifications_read(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> int:
    """Mark all unread notifications read for the current user."""
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == auth_ctx.user.id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    for n in rows:
        n.is_read = True
        n.read_at = now
    db.commit()
    return len(rows)


def purge_expired_notifications(db: Session, *, settings: Settings) -> int:
    """Delete notifications past configured retention expiry."""
    now = datetime.now(UTC)
    res = db.execute(
        delete(Notification).where(
            Notification.expires_at.is_not(None),
            Notification.expires_at <= now,
        )
    )
    return int(res.rowcount or 0)
