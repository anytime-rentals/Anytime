"""Delivery-job-scoped in-app chat backed by PostgreSQL, Redis Pub/Sub, presence & rate limits."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import WebSocket
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import (
    AdminPermissionScope,
    ChatMessageType,
    ChatReportStatus,
    DeliveryConversationStatus,
    DeliveryLegStatus,
    NotificationCategory,
    SecurityEventSeverity,
)
from app.core.exceptions import AnytimeError
from app.models import (
    AdminAuditLog,
    DeliveryChatMessage,
    DeliveryChatReport,
    DeliveryConversation,
    DeliveryJob,
    User,
    UserPreference,
)
from app.modules.auth.security_service import enforce_rate_limit, record_security_event
from app.modules.notifications.service import create_notification
from app.schemas import (
    AdminChatModerationRequest,
    ChatMessageOut,
    ChatMessageSendRequest,
    ChatReportCreateRequest,
    ChatReportOut,
    DeliveryConversationOut,
)
from app.services.realtime_service import realtime_broker
from app.services.redis_service import get_online_user_ids, set_presence

_ACTIVE_DELIVERY_STATUSES = {
    DeliveryLegStatus.ACCEPTED.value,
    DeliveryLegStatus.PARTNER_TO_PICKUP.value,
    DeliveryLegStatus.ITEM_COLLECTED.value,
    DeliveryLegStatus.IN_TRANSIT.value,
}
_ENDED_DELIVERY_STATUSES = {
    DeliveryLegStatus.DELIVERED.value,
    DeliveryLegStatus.RETURNED_TO_ORIGIN.value,
    DeliveryLegStatus.CANCELLED.value,
    DeliveryLegStatus.FAILED.value,
}

QUICK_REPLIES = [
    "On my way to pickup location.",
    "Arrived at pickup point.",
    "Item collected safely — starting transit.",
    "Arriving at drop-off in ~10 minutes.",
    "Delivered — please inspect and confirm in app.",
]

_SCRIPT_OR_TAG_RE = re.compile(
    r"(?:<\s*/?\s*(?:script|iframe|object|embed|svg|style|img|video|audio|link|meta)\b|\bon[a-z]+\s*=|javascript\s*:|data\s*:\s*text/html)",
    re.I,
)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_HANDOVER_OR_OTP_LEAK_RE = re.compile(
    r"\b(?:otp|handover(?:\s+code)?|verification\s+code|passcode|(?:pickup|return|delivery|security|secret)\s+code|code\s*[:=\-]|pin\s*[:=\-])[^0-9]{0,10}\b\d{4,6}\b",
    re.I,
)


def _sanitize_chat_body(raw: str) -> str:
    text = raw.strip()
    if _SCRIPT_OR_TAG_RE.search(text):
        raise AnytimeError(
            code="UNSAFE_CHAT_CONTENT",
            message="HTML/script markup is not permitted in chat messages.",
            status_code=422,
        )
    cleaned = _HTML_TAG_RE.sub("", text).strip()
    if not cleaned:
        raise AnytimeError(
            code="EMPTY_CHAT_MESSAGE",
            message="Message cannot be empty.",
            status_code=422,
        )
    if _HANDOVER_OR_OTP_LEAK_RE.search(cleaned):
        raise AnytimeError(
            code="SENSITIVE_CODE_BLOCKED",
            message="Do not share OTPs or In-App Handover Codes through chat.",
            status_code=422,
        )
    return cleaned[:1000]


def _resolve_chat_actor(
    db: Session,
    *,
    job_id: UUID,
    user_id: UUID,
) -> tuple[DeliveryJob, DeliveryConversation, str]:
    """Load job & conversation, sync reassignment, and verify caller membership strictly."""
    job = db.scalar(
        select(DeliveryJob)
        .options(selectinload(DeliveryJob.rental))
        .where(DeliveryJob.id == job_id)
    )
    if job is None or job.rental is None:
        raise AnytimeError(
            code="JOB_NOT_FOUND",
            message="Delivery job was not found.",
            status_code=404,
        )
    if job.assigned_partner_id is None and job.status not in _ENDED_DELIVERY_STATUSES:
        raise AnytimeError(
            code="CHAT_UNAVAILABLE",
            message="Delivery chat opens once a partner accepts this job.",
            status_code=409,
        )

    rental = job.rental
    if user_id == rental.owner_id:
        actor_role = "OWNER"
    elif user_id == rental.renter_id:
        actor_role = "RENTER"
    elif job.assigned_partner_id is not None and user_id == job.assigned_partner_id:
        actor_role = "DELIVERY_PARTNER"
    else:
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not authorized for this delivery job conversation.",
            status_code=403,
        )

    conv = db.scalar(
        select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == job.id)
    )
    now = datetime.now(UTC)
    desired_status = (
        DeliveryConversationStatus.READ_ONLY.value
        if job.status in _ENDED_DELIVERY_STATUSES
        else DeliveryConversationStatus.ACTIVE.value
    )
    if conv is None:
        candidate = DeliveryConversation(
            delivery_job_id=job.id,
            rental_id=rental.id,
            owner_id=rental.owner_id,
            renter_id=rental.renter_id,
            assigned_partner_id=job.assigned_partner_id,
            status=desired_status,
            retention_until=(
                now + timedelta(days=30) if job.status in _ENDED_DELIVERY_STATUSES else None
            ),
        )
        try:
            with db.begin_nested():
                db.add(candidate)
                db.flush()
            db.commit()
            conv = candidate
            db.refresh(conv)
        except IntegrityError:
            db.rollback()
            conv = db.scalar(
                select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == job.id)
            )
            if conv is None:
                raise
    else:
        changed = False
        if conv.assigned_partner_id != job.assigned_partner_id:
            conv.assigned_partner_id = job.assigned_partner_id
            changed = True
        if conv.status != DeliveryConversationStatus.CLOSED.value and conv.status != desired_status:
            conv.status = desired_status
            if (
                desired_status == DeliveryConversationStatus.READ_ONLY.value
                and conv.retention_until is None
            ):
                conv.retention_until = now + timedelta(days=30)
            changed = True
        if changed:
            db.commit()
            db.refresh(conv)

    if conv.retention_until is not None and ensure_utc(conv.retention_until) <= now:
        raise AnytimeError(
            code="CHAT_RETENTION_EXPIRED",
            message="Chat history retention period for this completed job has expired.",
            status_code=410,
        )
    return job, conv, actor_role


def _user_display_map(db: Session, user_ids: set[UUID]) -> dict[UUID, str]:
    if not user_ids:
        return {}
    users = list(
        db.scalars(
            select(User).options(selectinload(User.profile)).where(User.id.in_(user_ids))
        ).all()
    )
    out: dict[UUID, str] = {}
    for u in users:
        if u.profile:
            out[u.id] = u.profile.display_name or u.profile.full_name
        else:
            out[u.id] = "Participant"
    return out


def _serialize_message(
    msg: DeliveryChatMessage,
    *,
    names: dict[UUID, str],
) -> ChatMessageOut:
    return ChatMessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender_id=msg.sender_id,
        sender_name=names.get(msg.sender_id, "Participant"),
        sender_role=msg.sender_role,
        message_type=ChatMessageType(msg.message_type),
        body="[Message removed by moderation]" if msg.deleted_at else msg.body,
        is_quick_reply=msg.is_quick_reply,
        delivered_at=ensure_utc(msg.delivered_at) if msg.delivered_at else None,
        created_at=ensure_utc(msg.created_at),
    )


def _last_read_for_role(conv: DeliveryConversation, actor_role: str) -> datetime | None:
    if actor_role == "OWNER":
        return conv.owner_last_read_at
    if actor_role == "RENTER":
        return conv.renter_last_read_at
    return conv.partner_last_read_at


def serialize_conversation(
    db: Session,
    *,
    job: DeliveryJob,
    conv: DeliveryConversation,
    actor_id: UUID,
    actor_role: str,
    limit: int = 80,
) -> DeliveryConversationOut:
    msg_rows = list(
        db.scalars(
            select(DeliveryChatMessage)
            .where(DeliveryChatMessage.conversation_id == conv.id)
            .order_by(DeliveryChatMessage.created_at.asc())
            .limit(min(max(limit, 1), 200))
        ).all()
    )
    sender_ids = {m.sender_id for m in msg_rows}
    names = _user_display_map(db, sender_ids)

    last_read = _last_read_for_role(conv, actor_role)
    unread_stmt = select(func.count(DeliveryChatMessage.id)).where(
        DeliveryChatMessage.conversation_id == conv.id,
        DeliveryChatMessage.sender_id != actor_id,
        DeliveryChatMessage.deleted_at.is_(None),
    )
    if last_read is not None:
        unread_stmt = unread_stmt.where(
            DeliveryChatMessage.created_at > ensure_utc(last_read)
        )
    unread_count = int(db.scalar(unread_stmt) or 0)

    candidates = [str(conv.owner_id), str(conv.renter_id)]
    if conv.assigned_partner_id:
        candidates.append(str(conv.assigned_partner_id))
    online_ids = set(
        get_online_user_ids(
            namespace="chat",
            entity_id=str(job.id),
            candidate_user_ids=candidates,
        )
    )
    online_roles: list[str] = []
    if str(conv.owner_id) in online_ids:
        online_roles.append("OWNER")
    if str(conv.renter_id) in online_ids:
        online_roles.append("RENTER")
    if conv.assigned_partner_id and str(conv.assigned_partner_id) in online_ids:
        online_roles.append("DELIVERY_PARTNER")

    blocked_list = [str(x) for x in (conv.blocked_user_ids_json or [])]
    is_read_only = conv.status in (
        DeliveryConversationStatus.READ_ONLY.value,
        DeliveryConversationStatus.CLOSED.value,
    ) or bool(blocked_list)

    return DeliveryConversationOut(
        id=conv.id,
        delivery_job_id=job.id,
        job_code=job.job_code,
        rental_id=job.rental_id,
        rental_code=job.rental_code,
        leg_type=job.leg_type,
        job_status=job.status,
        status=DeliveryConversationStatus(conv.status),
        unread_count=unread_count,
        is_blocked_by_me=str(actor_id) in blocked_list,
        is_read_only=is_read_only,
        retention_until=(
            ensure_utc(conv.retention_until) if conv.retention_until else None
        ),
        online_participant_roles=online_roles,
        quick_replies=QUICK_REPLIES,
        messages=[_serialize_message(m, names=names) for m in msg_rows],
    )


def get_job_conversation(
    db: Session,
    *,
    job_id: UUID,
    user_id: UUID,
) -> DeliveryConversationOut:
    job, conv, actor_role = _resolve_chat_actor(db, job_id=job_id, user_id=user_id)
    return serialize_conversation(
        db,
        job=job,
        conv=conv,
        actor_id=user_id,
        actor_role=actor_role,
    )


def list_my_conversations(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> list[DeliveryConversationOut]:
    uid = auth_ctx.user.id
    rows = list(
        db.scalars(
            select(DeliveryConversation)
            .where(
                (DeliveryConversation.owner_id == uid)
                | (DeliveryConversation.renter_id == uid)
                | (DeliveryConversation.assigned_partner_id == uid)
            )
            .order_by(DeliveryConversation.updated_at.desc())
            .limit(40)
        ).all()
    )
    out: list[DeliveryConversationOut] = []
    for conv in rows:
        try:
            job, synced, actor_role = _resolve_chat_actor(
                db, job_id=conv.delivery_job_id, user_id=uid
            )
            out.append(
                serialize_conversation(
                    db,
                    job=job,
                    conv=synced,
                    actor_id=uid,
                    actor_role=actor_role,
                    limit=20,
                )
            )
        except AnytimeError:
            continue
    return out


def send_chat_message(
    db: Session,
    *,
    job_id: UUID,
    sender_id: UUID,
    payload: ChatMessageSendRequest,
    settings: Settings,
) -> ChatMessageOut:
    """Persist durable sanitized chat message, emit notification, and prepare Pub/Sub fanout."""
    enforce_rate_limit(
        scope="chat_message",
        identifier=f"{sender_id}:{job_id}",
        limit=settings.chat_rate_limit_per_minute,
        window_seconds=60,
        settings=settings,
        db=db,
        user_id=sender_id,
    )
    job, conv, actor_role = _resolve_chat_actor(db, job_id=job_id, user_id=sender_id)
    if conv.status != DeliveryConversationStatus.ACTIVE.value:
        raise AnytimeError(
            code="CHAT_READ_ONLY",
            message="Conversation is read-only after delivery completion.",
            status_code=409,
        )
    if conv.blocked_user_ids_json:
        raise AnytimeError(
            code="CHAT_BLOCKED",
            message="Messaging is paused because a participant reported/blocked this chat.",
            status_code=403,
        )

    cleaned_body = _sanitize_chat_body(payload.body)
    if payload.client_message_id:
        existing = db.scalar(
            select(DeliveryChatMessage).where(
                DeliveryChatMessage.conversation_id == conv.id,
                DeliveryChatMessage.sender_id == sender_id,
                DeliveryChatMessage.client_message_id == payload.client_message_id,
            )
        )
        if existing is not None:
            names = _user_display_map(db, {existing.sender_id})
            return _serialize_message(existing, names=names)

    now = datetime.now(UTC)
    msg = DeliveryChatMessage(
        conversation_id=conv.id,
        sender_id=sender_id,
        sender_role=actor_role,
        message_type=payload.message_type.value,
        body=cleaned_body,
        client_message_id=payload.client_message_id,
        is_quick_reply=payload.is_quick_reply,
        delivered_at=now,
    )
    db.add(msg)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if payload.client_message_id:
            existing = db.scalar(
                select(DeliveryChatMessage).where(
                    DeliveryChatMessage.conversation_id == conv.id,
                    DeliveryChatMessage.sender_id == sender_id,
                    DeliveryChatMessage.client_message_id == payload.client_message_id,
                )
            )
            if existing is not None:
                names = _user_display_map(db, {existing.sender_id})
                return _serialize_message(existing, names=names)
        raise

    if actor_role == "OWNER":
        conv.owner_last_read_at = now
    elif actor_role == "RENTER":
        conv.renter_last_read_at = now
    else:
        conv.partner_last_read_at = now

    names = _user_display_map(db, {sender_id})
    sender_name = names.get(sender_id, "Participant")

    # Notify counterparties with non-PII safe preview (never raw message body or phone numbers).
    recipients = {conv.owner_id, conv.renter_id}
    if conv.assigned_partner_id:
        recipients.add(conv.assigned_partner_id)
    recipients.discard(sender_id)
    for rid in recipients:
        create_notification(
            db,
            user_id=rid,
            category=NotificationCategory.CHAT_MESSAGE,
            title=f"New Delivery Message ({job.job_code})",
            body=(
                f"{sender_name} ({actor_role.replace('_', ' ').title()}) "
                f"sent an update on delivery {job.job_code}."
            ),
            entity_type="delivery_job",
            entity_id=str(job.id),
            dedupe_key=f"chat:{msg.id}:{rid}",
        )

    db.commit()
    db.refresh(msg)
    out = _serialize_message(msg, names=names)
    realtime_broker.broadcast_room_from_sync(
        room=f"chat:{job.id}",
        payload={"type": "chat_message", "message": out.model_dump(mode="json")},
        settings=settings,
    )
    return out


def mark_chat_read(
    db: Session,
    *,
    job_id: UUID,
    user_id: UUID,
    settings: Settings,
) -> dict[str, object]:
    job, conv, actor_role = _resolve_chat_actor(db, job_id=job_id, user_id=user_id)
    now = datetime.now(UTC)
    if actor_role == "OWNER":
        conv.owner_last_read_at = now
    elif actor_role == "RENTER":
        conv.renter_last_read_at = now
    else:
        conv.partner_last_read_at = now
    db.commit()

    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    show_receipts = pref.show_read_receipts if pref is not None else True
    if show_receipts:
        realtime_broker.broadcast_room_from_sync(
            room=f"chat:{job.id}",
            payload={
                "type": "chat_read",
                "job_id": str(job.id),
                "reader_role": actor_role,
                "read_at": now.isoformat(),
            },
            settings=settings,
        )
    return {"marked_read_at": now.isoformat(), "show_read_receipts": show_receipts}


def report_chat_abuse(
    db: Session,
    *,
    job_id: UUID,
    user_id: UUID,
    payload: ChatReportCreateRequest,
    settings: Settings,
) -> ChatReportOut:
    job, conv, _actor_role = _resolve_chat_actor(db, job_id=job_id, user_id=user_id)
    if payload.message_id is not None:
        target_msg = db.scalar(
            select(DeliveryChatMessage).where(
                DeliveryChatMessage.id == payload.message_id,
                DeliveryChatMessage.conversation_id == conv.id,
            )
        )
        if target_msg is None:
            raise AnytimeError(
                code="MESSAGE_NOT_FOUND",
                message="Reported message does not belong to this conversation.",
                status_code=404,
            )

    if payload.block_chat:
        blocked = [str(x) for x in (conv.blocked_user_ids_json or [])]
        if str(user_id) not in blocked:
            blocked.append(str(user_id))
            conv.blocked_user_ids_json = blocked

    report = DeliveryChatReport(
        conversation_id=conv.id,
        message_id=payload.message_id,
        reported_by_user_id=user_id,
        reason=payload.reason.strip(),
        details=payload.details.strip() if payload.details else None,
        block_chat=payload.block_chat,
        status=ChatReportStatus.OPEN.value,
    )
    db.add(report)
    record_security_event(
        db,
        event_type="CHAT_ABUSE_REPORTED",
        severity=SecurityEventSeverity.WARN,
        user_id=user_id,
        details={
            "conversation_id": str(conv.id),
            "job_id": str(job.id),
            "block_chat": payload.block_chat,
        },
    )
    db.commit()
    db.refresh(report)

    if payload.block_chat:
        realtime_broker.broadcast_room_from_sync(
            room=f"chat:{job.id}",
            payload={"type": "chat_blocked", "job_id": str(job.id)},
            settings=settings,
        )
    return ChatReportOut(
        id=report.id,
        conversation_id=conv.id,
        delivery_job_id=job.id,
        rental_code=job.rental_code,
        message_id=report.message_id,
        reported_by_user_id=report.reported_by_user_id,
        reason=report.reason,
        details=report.details,
        block_chat=report.block_chat,
        status=ChatReportStatus(report.status),
        reviewed_by_admin_id=report.reviewed_by_admin_id,
        resolution_notes=report.resolution_notes,
        created_at=ensure_utc(report.created_at),
    )


def revoke_partner_chat_on_reassignment(
    *,
    job_id: UUID,
    previous_partner_id: UUID,
    reason: str = "Delivery job reassigned",
    settings: Settings | None = None,
) -> None:
    set_presence(
        namespace="chat",
        entity_id=str(job_id),
        user_id=str(previous_partner_id),
        online=False,
        settings=settings,
    )
    realtime_broker.revoke_room_from_sync(
        room=f"chat:{job_id}",
        reason=reason,
        event_type="chat_access_revoked",
        only_user_id=previous_partner_id,
        close_code=4403,
        settings=settings,
    )


async def register_chat_websocket(
    *,
    job_id: UUID,
    user_id: UUID,
    actor_role: str,
    websocket: WebSocket,
    settings: Settings,
) -> bool:
    allowed = await realtime_broker.register(
        room=f"chat:{job_id}",
        websocket=websocket,
        user_id=user_id,
        max_connections_per_user=settings.ws_max_connections_per_user,
        metadata={"role": actor_role},
    )
    if allowed:
        set_presence(
            namespace="chat",
            entity_id=str(job_id),
            user_id=str(user_id),
            online=True,
            ttl_seconds=120,
            settings=settings,
        )
    return allowed


async def unregister_chat_websocket(
    *,
    job_id: UUID,
    user_id: UUID,
    websocket: WebSocket,
    settings: Settings,
) -> None:
    await realtime_broker.unregister(room=f"chat:{job_id}", websocket=websocket)
    set_presence(
        namespace="chat",
        entity_id=str(job_id),
        user_id=str(user_id),
        online=False,
        settings=settings,
    )


def admin_list_chat_reports(
    db: Session,
    *,
    status_filter: ChatReportStatus | None = None,
) -> list[ChatReportOut]:
    stmt = select(DeliveryChatReport).order_by(DeliveryChatReport.created_at.desc()).limit(200)
    if status_filter is not None:
        stmt = stmt.where(DeliveryChatReport.status == status_filter.value)
    reports = list(db.scalars(stmt).all())
    conv_ids = {r.conversation_id for r in reports}
    convs = {
        c.id: c
        for c in db.scalars(
            select(DeliveryConversation).where(DeliveryConversation.id.in_(conv_ids))
        ).all()
    }
    job_ids = {c.delivery_job_id for c in convs.values()}
    jobs = {
        j.id: j
        for j in db.scalars(select(DeliveryJob).where(DeliveryJob.id.in_(job_ids))).all()
    }
    out: list[ChatReportOut] = []
    for rep in reports:
        conv = convs.get(rep.conversation_id)
        job = jobs.get(conv.delivery_job_id) if conv else None
        if not conv or not job:
            continue
        out.append(
            ChatReportOut(
                id=rep.id,
                conversation_id=conv.id,
                delivery_job_id=job.id,
                rental_code=job.rental_code,
                message_id=rep.message_id,
                reported_by_user_id=rep.reported_by_user_id,
                reason=rep.reason,
                details=rep.details,
                block_chat=rep.block_chat,
                status=ChatReportStatus(rep.status),
                reviewed_by_admin_id=rep.reviewed_by_admin_id,
                resolution_notes=rep.resolution_notes,
                created_at=ensure_utc(rep.created_at),
            )
        )
    return out


def admin_get_chat_transcript(
    db: Session,
    *,
    report_id: UUID,
    admin_auth: AuthContext,
    reason: str,
) -> list[ChatMessageOut]:
    """Authorized Trust/Security admin access to reported chat transcript (audited with reason)."""
    rep = db.scalar(select(DeliveryChatReport).where(DeliveryChatReport.id == report_id))
    if rep is None:
        raise AnytimeError(
            code="REPORT_NOT_FOUND", message="Chat report not found.", status_code=404
        )
    msgs = list(
        db.scalars(
            select(DeliveryChatMessage)
            .where(DeliveryChatMessage.conversation_id == rep.conversation_id)
            .order_by(DeliveryChatMessage.created_at.asc())
            .limit(200)
        ).all()
    )
    names = _user_display_map(db, {m.sender_id for m in msgs})
    scope_label = (
        admin_auth.admin_scopes[0].value
        if admin_auth.admin_scopes
        else AdminPermissionScope.SUPER_ADMIN.value
    )
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_auth.user.id,
            action="CHAT_TRANSCRIPT_ACCESSED",
            entity_type="delivery_chat_report",
            entity_id=str(rep.id),
            permission_scope=scope_label,
            reason=reason.strip(),
            metadata_json={"conversation_id": str(rep.conversation_id)},
        )
    )
    record_security_event(
        db,
        event_type="SENSITIVE_CHAT_TRANSCRIPT_ACCESSED",
        severity=SecurityEventSeverity.WARN,
        user_id=admin_auth.user.id,
        details={
            "report_id": str(rep.id),
            "conversation_id": str(rep.conversation_id),
            "reason": reason.strip(),
        },
    )
    db.commit()
    return [_serialize_message(m, names=names) for m in msgs]


def admin_moderate_chat_report(
    db: Session,
    *,
    report_id: UUID,
    admin_auth: AuthContext,
    payload: AdminChatModerationRequest,
    settings: Settings,
) -> ChatReportOut:
    rep = db.scalar(select(DeliveryChatReport).where(DeliveryChatReport.id == report_id))
    if rep is None:
        raise AnytimeError(
            code="REPORT_NOT_FOUND", message="Chat report not found.", status_code=404
        )
    conv = db.scalar(
        select(DeliveryConversation).where(DeliveryConversation.id == rep.conversation_id)
    )
    assert conv is not None
    job = db.scalar(select(DeliveryJob).where(DeliveryJob.id == conv.delivery_job_id))
    assert job is not None

    rep.status = payload.status
    rep.reviewed_by_admin_id = admin_auth.user.id
    rep.resolution_notes = payload.resolution_notes
    if payload.close_conversation:
        conv.status = DeliveryConversationStatus.CLOSED.value
        if rep.message_id is not None:
            msg = db.scalar(
                select(DeliveryChatMessage).where(DeliveryChatMessage.id == rep.message_id)
            )
            if msg is not None:
                msg.deleted_at = datetime.now(UTC)

    scope_label = (
        admin_auth.admin_scopes[0].value
        if admin_auth.admin_scopes
        else AdminPermissionScope.SUPER_ADMIN.value
    )
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_auth.user.id,
            action="CHAT_REPORT_MODERATED",
            entity_type="delivery_chat_report",
            entity_id=str(rep.id),
            permission_scope=scope_label,
            reason=payload.resolution_notes,
            metadata_json={
                "status": payload.status,
                "closed_conversation": payload.close_conversation,
            },
        )
    )
    db.commit()
    db.refresh(rep)

    if payload.close_conversation:
        realtime_broker.revoke_room_from_sync(
            room=f"chat:{job.id}",
            reason="Conversation closed by moderation",
            event_type="chat_access_revoked",
            close_code=4403,
            settings=settings,
        )

    return ChatReportOut(
        id=rep.id,
        conversation_id=conv.id,
        delivery_job_id=job.id,
        rental_code=job.rental_code,
        message_id=rep.message_id,
        reported_by_user_id=rep.reported_by_user_id,
        reason=rep.reason,
        details=rep.details,
        block_chat=rep.block_chat,
        status=ChatReportStatus(rep.status),
        reviewed_by_admin_id=rep.reviewed_by_admin_id,
        resolution_notes=rep.resolution_notes,
        created_at=ensure_utc(rep.created_at),
    )
