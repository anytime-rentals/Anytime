import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    DisputeCategory,
    DisputeEventType,
    DisputeStatus,
    EvidenceUploadStatus,
    NotificationCategory,
    RentalEventType,
)
from app.core.exceptions import AnytimeError
from app.models import (
    AdminAuditLog,
    DeliveryJob,
    DisputeEvent,
    DisputeEvidence,
    DisputeMessage,
    Rental,
    RentalDispute,
    RentalEvent,
    RentalEvidence,
)
from app.modules.evidence_disputes.evidence_service import serialize_evidence
from app.modules.notifications.service import create_notification
from app.schemas import (
    AdminDisputeUpdateRequest,
    DisputeAttachEvidenceRequest,
    DisputeCreateRequest,
    DisputeMessageCreateRequest,
)

_DISPUTE_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def _generate_dispute_code() -> str:
    return "DSP-" + "".join(secrets.choice(_DISPUTE_CODE_ALPHABET) for _ in range(8))


def _load_dispute(db: Session, *, dispute_id: UUID, for_update: bool = False) -> RentalDispute:
    stmt = (
        select(RentalDispute)
        .execution_options(populate_existing=True)
        .options(
            selectinload(RentalDispute.rental),
            selectinload(RentalDispute.messages),
            selectinload(RentalDispute.evidence_links).selectinload(DisputeEvidence.evidence),
            selectinload(RentalDispute.events),
        )
        .where(RentalDispute.id == dispute_id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    dispute = db.scalar(stmt)
    if dispute is None:
        raise AnytimeError(
            code="DISPUTE_NOT_FOUND", message="Dispute was not found.", status_code=404
        )
    return dispute


def serialize_dispute(dispute: RentalDispute, *, for_admin: bool = False) -> dict:
    """Serialize dispute; internal admin notes are strictly excluded for non-admin callers."""
    rental_code = dispute.rental.rental_code if dispute.rental else ""
    visible_messages = [
        {
            "id": m.id,
            "dispute_id": m.dispute_id,
            "sender_id": m.sender_id,
            "sender_role": m.sender_role,
            "message_text": m.message_text,
            "is_internal_admin_note": m.is_internal_admin_note,
            "created_at": ensure_utc(m.created_at),
        }
        for m in dispute.messages
        if for_admin or not m.is_internal_admin_note
    ]
    visible_events = []
    for ev in dispute.events:
        if not for_admin and ev.event_type == DisputeEventType.ADMIN_ASSIGNED.value:
            meta = {"assigned": True}
        else:
            meta = dict(ev.metadata_json or {})
        visible_events.append(
            {
                "id": ev.id,
                "dispute_id": ev.dispute_id,
                "actor_id": ev.actor_id,
                "event_type": DisputeEventType(ev.event_type),
                "from_status": DisputeStatus(ev.from_status) if ev.from_status else None,
                "to_status": DisputeStatus(ev.to_status) if ev.to_status else None,
                "metadata": meta,
                "created_at": ensure_utc(ev.created_at),
            }
        )

    payload: dict = {
        "id": dispute.id,
        "dispute_code": dispute.dispute_code,
        "rental_id": dispute.rental_id,
        "rental_code": rental_code,
        "delivery_job_id": dispute.delivery_job_id,
        "opened_by_user_id": dispute.opened_by_user_id,
        "against_user_id": dispute.against_user_id,
        "category": DisputeCategory(dispute.category),
        "title": dispute.title,
        "description": dispute.description,
        "status": DisputeStatus(dispute.status),
        "assigned_admin_id": dispute.assigned_admin_id,
        "additional_info_requested_from": dispute.additional_info_requested_from,
        "additional_info_prompt": dispute.additional_info_prompt,
        "resolution_summary": dispute.resolution_summary,
        "resolved_at": ensure_utc(dispute.resolved_at) if dispute.resolved_at else None,
        "closed_at": ensure_utc(dispute.closed_at) if dispute.closed_at else None,
        "messages": visible_messages,
        "evidence_links": [
            {
                "id": link.id,
                "dispute_id": link.dispute_id,
                "evidence_id": link.evidence_id,
                "attached_by_user_id": link.attached_by_user_id,
                "notes": link.notes,
                "evidence": serialize_evidence(link.evidence),
                "created_at": ensure_utc(link.created_at),
            }
            for link in dispute.evidence_links
            if link.evidence is not None
        ],
        "events": visible_events,
        "created_at": ensure_utc(dispute.created_at),
        "updated_at": ensure_utc(dispute.updated_at),
    }
    if for_admin:
        payload["internal_admin_notes"] = dispute.internal_admin_notes
        payload["resolved_by_admin_id"] = dispute.resolved_by_admin_id
    return payload


def create_dispute(
    db: Session,
    *,
    actor_id: UUID,
    payload: DisputeCreateRequest,
    settings: Settings,
) -> dict:
    """Owner or renter opens a structured dispute tied to Rental ID & optional evidence."""
    rental = db.scalar(select(Rental).where(Rental.id == payload.rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if actor_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the rental owner or renter can open a dispute.",
            status_code=403,
        )

    now = datetime.now(UTC)
    since = now - timedelta(hours=1)
    recent_count = (
        db.scalar(
            select(func.count(RentalDispute.id)).where(
                RentalDispute.opened_by_user_id == actor_id,
                RentalDispute.created_at >= since,
            )
        )
        or 0
    )
    if recent_count >= settings.dispute_create_rate_limit_per_hour:
        raise AnytimeError(
            code="DISPUTE_RATE_LIMITED",
            message="Dispute creation rate limit reached. Try again later.",
            status_code=429,
        )

    if payload.delivery_job_id is not None:
        job = db.scalar(select(DeliveryJob).where(DeliveryJob.id == payload.delivery_job_id))
        if job is None or job.rental_id != rental.id:
            raise AnytimeError(
                code="JOB_RENTAL_MISMATCH",
                message="Delivery job does not belong to this rental.",
                status_code=400,
            )

    against_id = rental.renter_id if actor_id == rental.owner_id else rental.owner_id
    dispute = RentalDispute(
        dispute_code=_generate_dispute_code(),
        rental_id=rental.id,
        delivery_job_id=payload.delivery_job_id,
        opened_by_user_id=actor_id,
        against_user_id=against_id,
        category=payload.category.value,
        title=payload.title.strip(),
        description=payload.description.strip(),
        status=DisputeStatus.OPEN.value,
    )
    db.add(dispute)
    db.flush()

    for ev_id in dict.fromkeys(payload.evidence_ids):
        ev = db.scalar(select(RentalEvidence).where(RentalEvidence.id == ev_id))
        if (
            ev is None
            or ev.rental_id != rental.id
            or ev.upload_status != EvidenceUploadStatus.UPLOADED.value
        ):
            raise AnytimeError(
                code="INVALID_EVIDENCE_REFERENCE",
                message="Attached evidence must belong to this rental and be uploaded.",
                status_code=400,
            )
        db.add(
            DisputeEvidence(
                dispute_id=dispute.id,
                evidence_id=ev.id,
                attached_by_user_id=actor_id,
            )
        )

    db.add(
        DisputeEvent(
            dispute_id=dispute.id,
            actor_id=actor_id,
            event_type=DisputeEventType.DISPUTE_CREATED.value,
            from_status=None,
            to_status=DisputeStatus.OPEN.value,
            metadata_json={"category": payload.category.value, "rental_code": rental.rental_code},
        )
    )
    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=RentalEventType.DISPUTE_OPENED.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={
                "dispute_code": dispute.dispute_code,
                "category": payload.category.value,
            },
        )
    )
    create_notification(
        db,
        user_id=dispute.against_user_id,
        category=NotificationCategory.DISPUTE_UPDATE,
        title=f"Dispute Opened ({dispute.dispute_code})",
        body=f"A dispute was opened on rental {rental.rental_code}.",
        entity_type="dispute",
        entity_id=str(dispute.id),
        dedupe_key=f"dsp_open:{dispute.id}",
    )
    db.commit()
    return serialize_dispute(_load_dispute(db, dispute_id=dispute.id), for_admin=False)


def list_disputes_for_user(
    db: Session, *, user_id: UUID, rental_id: UUID | None = None
) -> list[dict]:
    stmt = (
        select(RentalDispute)
        .options(
            selectinload(RentalDispute.rental),
            selectinload(RentalDispute.messages),
            selectinload(RentalDispute.evidence_links).selectinload(DisputeEvidence.evidence),
            selectinload(RentalDispute.events),
        )
        .where(
            (RentalDispute.opened_by_user_id == user_id)
            | (RentalDispute.against_user_id == user_id)
        )
        .order_by(RentalDispute.created_at.desc())
    )
    if rental_id is not None:
        stmt = stmt.where(RentalDispute.rental_id == rental_id)
    return [serialize_dispute(d, for_admin=False) for d in db.scalars(stmt).all()]


def get_dispute_detail(
    db: Session, *, dispute_id: UUID, viewer_id: UUID, is_admin: bool
) -> dict:
    dispute = _load_dispute(db, dispute_id=dispute_id)
    if not is_admin and viewer_id not in (
        dispute.opened_by_user_id,
        dispute.against_user_id,
    ):
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not authorized to view this dispute.",
            status_code=403,
        )
    return serialize_dispute(dispute, for_admin=is_admin)


def add_dispute_message(
    db: Session,
    *,
    dispute_id: UUID,
    actor_id: UUID,
    is_admin: bool,
    payload: DisputeMessageCreateRequest,
) -> dict:
    dispute = _load_dispute(db, dispute_id=dispute_id, for_update=True)
    if not is_admin and actor_id not in (
        dispute.opened_by_user_id,
        dispute.against_user_id,
    ):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only dispute participants or Admin can post messages.",
            status_code=403,
        )
    if payload.is_internal_admin_note and not is_admin:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only Admin can create internal notes.",
            status_code=403,
        )
    if not is_admin and dispute.status in (
        DisputeStatus.CLOSED.value,
        DisputeStatus.REJECTED.value,
    ):
        raise AnytimeError(
            code="DISPUTE_CLOSED",
            message="Cannot post new messages to a closed or rejected dispute.",
            status_code=409,
        )

    rental = dispute.rental
    if is_admin:
        sender_role = "ADMIN"
    elif rental and actor_id == rental.owner_id:
        sender_role = "OWNER"
    else:
        sender_role = "RENTER"

    db.add(
        DisputeMessage(
            dispute_id=dispute.id,
            sender_id=actor_id,
            sender_role=sender_role,
            message_text=payload.message_text.strip(),
            is_internal_admin_note=payload.is_internal_admin_note,
        )
    )
    if not payload.is_internal_admin_note:
        db.add(
            DisputeEvent(
                dispute_id=dispute.id,
                actor_id=actor_id,
                event_type=DisputeEventType.MESSAGE_ADDED.value,
                from_status=dispute.status,
                to_status=dispute.status,
                metadata_json={"sender_role": sender_role},
            )
        )
    db.commit()
    return serialize_dispute(_load_dispute(db, dispute_id=dispute.id), for_admin=is_admin)


def attach_dispute_evidence(
    db: Session,
    *,
    dispute_id: UUID,
    actor_id: UUID,
    is_admin: bool,
    payload: DisputeAttachEvidenceRequest,
) -> dict:
    dispute = _load_dispute(db, dispute_id=dispute_id, for_update=True)
    if not is_admin and actor_id not in (
        dispute.opened_by_user_id,
        dispute.against_user_id,
    ):
        raise AnytimeError(
            code="FORBIDDEN",
            message="You are not authorized to attach evidence to this dispute.",
            status_code=403,
        )
    if not is_admin and dispute.status in (
        DisputeStatus.CLOSED.value,
        DisputeStatus.REJECTED.value,
    ):
        raise AnytimeError(
            code="DISPUTE_CLOSED",
            message="Cannot attach evidence to a closed or rejected dispute.",
            status_code=409,
        )

    ev = db.scalar(select(RentalEvidence).where(RentalEvidence.id == payload.evidence_id))
    if (
        ev is None
        or ev.rental_id != dispute.rental_id
        or ev.upload_status != EvidenceUploadStatus.UPLOADED.value
    ):
        raise AnytimeError(
            code="INVALID_EVIDENCE_REFERENCE",
            message="Evidence must be uploaded and belong to the same Rental ID.",
            status_code=400,
        )

    existing = db.scalar(
        select(DisputeEvidence).where(
            DisputeEvidence.dispute_id == dispute.id,
            DisputeEvidence.evidence_id == ev.id,
        )
    )
    if existing is None:
        db.add(
            DisputeEvidence(
                dispute_id=dispute.id,
                evidence_id=ev.id,
                attached_by_user_id=actor_id,
                notes=payload.notes.strip() if payload.notes else None,
            )
        )
        db.add(
            DisputeEvent(
                dispute_id=dispute.id,
                actor_id=actor_id,
                event_type=DisputeEventType.EVIDENCE_ATTACHED.value,
                from_status=dispute.status,
                to_status=dispute.status,
                metadata_json={"evidence_id": str(ev.id), "stage": ev.stage},
            )
        )
        db.commit()

    return serialize_dispute(_load_dispute(db, dispute_id=dispute.id), for_admin=is_admin)


def list_disputes_for_admin(
    db: Session,
    *,
    status_filter: DisputeStatus | None = None,
    category_filter: DisputeCategory | None = None,
) -> list[dict]:
    stmt = (
        select(RentalDispute)
        .options(
            selectinload(RentalDispute.rental),
            selectinload(RentalDispute.messages),
            selectinload(RentalDispute.evidence_links).selectinload(DisputeEvidence.evidence),
            selectinload(RentalDispute.events),
        )
        .order_by(RentalDispute.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(RentalDispute.status == status_filter.value)
    if category_filter is not None:
        stmt = stmt.where(RentalDispute.category == category_filter.value)
    return [serialize_dispute(d, for_admin=True) for d in db.scalars(stmt).all()]


def admin_update_dispute(
    db: Session,
    *,
    dispute_id: UUID,
    admin_id: UUID,
    payload: AdminDisputeUpdateRequest,
) -> dict:
    """Admin assigns, requests additional info, changes status, resolves/rejects/closes."""
    dispute = _load_dispute(db, dispute_id=dispute_id, for_update=True)
    now = datetime.now(UTC)
    prev_status = dispute.status

    if payload.assigned_admin_id is not None:
        dispute.assigned_admin_id = payload.assigned_admin_id
        db.add(
            DisputeEvent(
                dispute_id=dispute.id,
                actor_id=admin_id,
                event_type=DisputeEventType.ADMIN_ASSIGNED.value,
                from_status=dispute.status,
                to_status=dispute.status,
                metadata_json={"assigned_admin_id": str(payload.assigned_admin_id)},
            )
        )

    if payload.internal_admin_notes is not None:
        dispute.internal_admin_notes = payload.internal_admin_notes

    if payload.additional_info_requested_from is not None:
        dispute.additional_info_requested_from = payload.additional_info_requested_from
    if payload.additional_info_prompt is not None:
        dispute.additional_info_prompt = payload.additional_info_prompt

    if payload.resolution_summary is not None:
        dispute.resolution_summary = payload.resolution_summary.strip()

    if payload.status is not None and payload.status.value != dispute.status:
        if payload.status == DisputeStatus.RESOLVED and not (
            payload.resolution_summary or dispute.resolution_summary
        ):
            raise AnytimeError(
                code="RESOLUTION_SUMMARY_REQUIRED",
                message="A resolution summary is required to mark a dispute RESOLVED.",
                status_code=400,
            )
        if payload.status == DisputeStatus.REJECTED and not (
            payload.resolution_summary or dispute.resolution_summary
        ):
            raise AnytimeError(
                code="REJECTION_REASON_REQUIRED",
                message="A summary/reason is required to reject a dispute.",
                status_code=400,
            )

        dispute.status = payload.status.value
        if payload.status == DisputeStatus.RESOLVED:
            dispute.resolved_by_admin_id = admin_id
            dispute.resolved_at = now
            ev_type = DisputeEventType.DISPUTE_RESOLVED
            rental_ev = RentalEventType.DISPUTE_RESOLVED
        elif payload.status == DisputeStatus.REJECTED:
            dispute.resolved_by_admin_id = admin_id
            dispute.closed_at = now
            ev_type = DisputeEventType.DISPUTE_REJECTED
            rental_ev = RentalEventType.DISPUTE_UPDATED
        elif payload.status == DisputeStatus.CLOSED:
            dispute.closed_at = now
            ev_type = DisputeEventType.DISPUTE_CLOSED
            rental_ev = RentalEventType.DISPUTE_UPDATED
        elif payload.status == DisputeStatus.WAITING_FOR_INFORMATION:
            ev_type = DisputeEventType.ADDITIONAL_INFO_REQUESTED
            rental_ev = RentalEventType.DISPUTE_UPDATED
        else:
            ev_type = DisputeEventType.STATUS_CHANGED
            rental_ev = RentalEventType.DISPUTE_UPDATED

        db.add(
            DisputeEvent(
                dispute_id=dispute.id,
                actor_id=admin_id,
                event_type=ev_type.value,
                from_status=prev_status,
                to_status=dispute.status,
                metadata_json={},
            )
        )
        db.add(
            RentalEvent(
                rental_id=dispute.rental_id,
                actor_id=admin_id,
                event_type=rental_ev.value,
                from_status=dispute.rental.status if dispute.rental else None,
                to_status=dispute.rental.status if dispute.rental else None,
                metadata_json={
                    "dispute_code": dispute.dispute_code,
                    "dispute_status": dispute.status,
                },
            )
        )

    for uid in (dispute.opened_by_user_id, dispute.against_user_id):
        create_notification(
            db,
            user_id=uid,
            category=NotificationCategory.DISPUTE_UPDATE,
            title=f"Dispute Updated ({dispute.dispute_code})",
            body=f"Dispute {dispute.dispute_code} status is now {dispute.status}.",
            entity_type="dispute",
            entity_id=str(dispute.id),
        )
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_id,
            action="DISPUTE_UPDATED",
            entity_type="rental_dispute",
            entity_id=str(dispute.id),
            metadata_json={
                "dispute_code": dispute.dispute_code,
                "from_status": prev_status,
                "to_status": dispute.status,
            },
        )
    )
    db.commit()
    return serialize_dispute(_load_dispute(db, dispute_id=dispute.id), for_admin=True)
