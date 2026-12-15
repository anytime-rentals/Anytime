import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import (
    ConditionStage,
    DisputeStatus,
    EvidenceCheckpointStatus,
    EvidenceMissingReason,
    EvidencePartyRole,
    EvidenceUploadStatus,
    ItemMediaType,
    RentalEventType,
    RentalStatus,
)
from app.core.exceptions import AnytimeError
from app.models import (
    DeliveryJob,
    EvidenceRequirementConfig,
    Rental,
    RentalDispute,
    RentalEvent,
    RentalEvidence,
    RentalEvidenceCheckpoint,
)
from app.services.storage import StorageProviderProtocol

_EXTENSION_BY_MIME: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}


def sanitize_filename(raw_name: str, mime_type: str) -> str:
    """Produce a safe server-side filename stripped of path traversal characters."""
    base = Path(raw_name).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)[:100]
    ext = _EXTENSION_BY_MIME.get(mime_type.lower(), "")
    if not cleaned or cleaned in (".", ".."):
        return f"evidence{ext}"
    if ext and not cleaned.lower().endswith(ext):
        return f"{Path(cleaned).stem[:80]}{ext}"
    return cleaned


def resolve_evidence_config(db: Session) -> EvidenceRequirementConfig:
    """Load the active DB-configured evidence policy (falls back to active row)."""
    cfg = db.scalar(
        select(EvidenceRequirementConfig)
        .where(
            EvidenceRequirementConfig.is_active.is_(True),
            EvidenceRequirementConfig.is_default.is_(True),
        )
        .order_by(EvidenceRequirementConfig.created_at.desc())
    )
    if cfg is None:
        cfg = db.scalar(
            select(EvidenceRequirementConfig).where(
                EvidenceRequirementConfig.is_active.is_(True)
            )
        )
    if cfg is None:
        raise AnytimeError(
            code="EVIDENCE_POLICY_MISSING",
            message="Evidence requirement policy is not configured.",
            status_code=500,
        )
    return cfg


def get_or_create_checkpoint(
    db: Session,
    *,
    rental_id: UUID,
    stage: ConditionStage,
    config: EvidenceRequirementConfig | None = None,
) -> RentalEvidenceCheckpoint:
    """Return existing RentalEvidenceCheckpoint or initialize an OPEN one."""
    checkpoint = db.scalar(
        select(RentalEvidenceCheckpoint)
        .options(selectinload(RentalEvidenceCheckpoint.evidence_items))
        .where(
            RentalEvidenceCheckpoint.rental_id == rental_id,
            RentalEvidenceCheckpoint.stage == stage.value,
        )
        .with_for_update()
    )
    if checkpoint is not None:
        return checkpoint

    cfg = config or resolve_evidence_config(db)
    checkpoint = RentalEvidenceCheckpoint(
        rental_id=rental_id,
        stage=stage.value,
        status=EvidenceCheckpointStatus.OPEN.value,
        config_code=cfg.code,
    )
    db.add(checkpoint)
    db.flush()
    return checkpoint


def serialize_evidence(ev: RentalEvidence) -> dict:
    """Serialize RentalEvidence metadata without exposing storage keys or signed URLs."""
    return {
        "id": ev.id,
        "rental_id": ev.rental_id,
        "checkpoint_id": ev.checkpoint_id,
        "delivery_job_id": ev.delivery_job_id,
        "submitted_by_user_id": ev.submitted_by_user_id,
        "submitter_role": EvidencePartyRole(ev.submitter_role),
        "stage": ConditionStage(ev.stage),
        "media_type": ItemMediaType(ev.media_type),
        "safe_filename": ev.safe_filename,
        "mime_type": ev.mime_type,
        "file_size_bytes": ev.file_size_bytes,
        "upload_status": EvidenceUploadStatus(ev.upload_status),
        "upload_expires_at": ensure_utc(ev.upload_expires_at),
        "uploaded_at": ensure_utc(ev.uploaded_at) if ev.uploaded_at else None,
        "captured_at": ensure_utc(ev.captured_at) if ev.captured_at else None,
        "description": ev.description,
        "condition_notes": ev.condition_notes,
        "accessories_notes": ev.accessories_notes,
        "visible_defects_notes": ev.visible_defects_notes,
        "is_append_only": ev.is_append_only,
        "is_locked": ev.is_locked,
        "created_at": ensure_utc(ev.created_at),
    }


def serialize_checkpoint(
    checkpoint: RentalEvidenceCheckpoint,
    *,
    config: EvidenceRequirementConfig,
) -> dict:
    visible_items = [
        ev
        for ev in checkpoint.evidence_items
        if ev.upload_status != EvidenceUploadStatus.DELETED.value
    ]
    owner_photos = sum(
        1
        for ev in visible_items
        if ev.submitter_role == EvidencePartyRole.OWNER.value
        and ev.media_type == ItemMediaType.IMAGE.value
        and ev.upload_status == EvidenceUploadStatus.UPLOADED.value
        and not ev.is_append_only
    )
    renter_photos = sum(
        1
        for ev in visible_items
        if ev.submitter_role == EvidencePartyRole.RENTER.value
        and ev.media_type == ItemMediaType.IMAGE.value
        and ev.upload_status == EvidenceUploadStatus.UPLOADED.value
        and not ev.is_append_only
    )
    return {
        "id": checkpoint.id,
        "rental_id": checkpoint.rental_id,
        "stage": ConditionStage(checkpoint.stage),
        "status": EvidenceCheckpointStatus(checkpoint.status),
        "config_code": checkpoint.config_code,
        "min_photo_count": config.min_photo_count,
        "max_photo_count": config.max_photo_count,
        "max_video_count": config.max_video_count,
        "owner_submitted_at": (
            ensure_utc(checkpoint.owner_submitted_at)
            if checkpoint.owner_submitted_at
            else None
        ),
        "renter_submitted_at": (
            ensure_utc(checkpoint.renter_submitted_at)
            if checkpoint.renter_submitted_at
            else None
        ),
        "locked_at": ensure_utc(checkpoint.locked_at) if checkpoint.locked_at else None,
        "exception_reason": (
            EvidenceMissingReason(checkpoint.exception_reason)
            if checkpoint.exception_reason
            else None
        ),
        "exception_reported_by_user_id": checkpoint.exception_reported_by_user_id,
        "exception_notes": checkpoint.exception_notes,
        "owner_uploaded_photos": owner_photos,
        "renter_uploaded_photos": renter_photos,
        "evidence_items": [serialize_evidence(ev) for ev in visible_items],
    }


def _assert_upload_rate_limit(
    db: Session, *, user_id: UUID, settings: Settings, now: datetime
) -> None:
    since = now - timedelta(seconds=60)
    recent_count = (
        db.scalar(
            select(func.count(RentalEvidence.id)).where(
                RentalEvidence.submitted_by_user_id == user_id,
                RentalEvidence.created_at >= since,
            )
        )
        or 0
    )
    if recent_count >= settings.evidence_upload_rate_limit_per_minute:
        raise AnytimeError(
            code="EVIDENCE_UPLOAD_RATE_LIMITED",
            message="Too many upload requests. Please wait before uploading more files.",
            status_code=429,
        )


def _validate_media_and_quotas(
    db: Session,
    *,
    checkpoint: RentalEvidenceCheckpoint,
    user_id: UUID,
    media_type: ItemMediaType,
    mime_type: str,
    file_size_bytes: int,
    config: EvidenceRequirementConfig,
    is_append_only: bool,
) -> str:
    normalized_mime = mime_type.strip().lower()
    allowed_mimes = {m.lower() for m in (config.allowed_mime_types_json or [])}
    if normalized_mime not in allowed_mimes or normalized_mime not in _EXTENSION_BY_MIME:
        raise AnytimeError(
            code="INVALID_MEDIA_TYPE",
            message=f"Unsupported media MIME type: {mime_type}.",
            status_code=400,
        )
    if media_type == ItemMediaType.IMAGE and not normalized_mime.startswith("image/"):
        raise AnytimeError(
            code="MEDIA_TYPE_MISMATCH",
            message="MIME type does not match IMAGE media_type.",
            status_code=400,
        )
    if media_type == ItemMediaType.VIDEO and not normalized_mime.startswith("video/"):
        raise AnytimeError(
            code="MEDIA_TYPE_MISMATCH",
            message="MIME type does not match VIDEO media_type.",
            status_code=400,
        )
    if file_size_bytes <= 0 or file_size_bytes > config.max_file_size_bytes:
        raise AnytimeError(
            code="FILE_SIZE_LIMIT_EXCEEDED",
            message=(
                f"File size exceeds allowed maximum of {config.max_file_size_bytes} bytes."
            ),
            status_code=400,
        )

    if not is_append_only:
        existing = list(
            db.scalars(
                select(RentalEvidence).where(
                    RentalEvidence.checkpoint_id == checkpoint.id,
                    RentalEvidence.submitted_by_user_id == user_id,
                    RentalEvidence.is_append_only.is_(False),
                    RentalEvidence.upload_status.in_(
                        [
                            EvidenceUploadStatus.PENDING_UPLOAD.value,
                            EvidenceUploadStatus.UPLOADED.value,
                        ]
                    ),
                )
            ).all()
        )
        photos = sum(1 for e in existing if e.media_type == ItemMediaType.IMAGE.value)
        videos = sum(1 for e in existing if e.media_type == ItemMediaType.VIDEO.value)
        if media_type == ItemMediaType.IMAGE and photos >= config.max_photo_count:
            raise AnytimeError(
                code="MAX_PHOTO_COUNT_EXCEEDED",
                message=f"Maximum of {config.max_photo_count} photos per checkpoint reached.",
                status_code=400,
            )
        if media_type == ItemMediaType.VIDEO and videos >= config.max_video_count:
            raise AnytimeError(
                code="MAX_VIDEO_COUNT_EXCEEDED",
                message=f"Maximum of {config.max_video_count} videos per checkpoint reached.",
                status_code=400,
            )

    return normalized_mime


def presign_rental_evidence_upload(
    db: Session,
    *,
    rental_id: UUID,
    actor_id: UUID,
    stage: ConditionStage,
    media_type: ItemMediaType,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
    captured_at: datetime | None,
    description: str | None,
    condition_notes: str | None,
    accessories_notes: str | None,
    visible_defects_notes: str | None,
    is_append_only: bool,
    dispute_id: UUID | None,
    settings: Settings,
    storage: StorageProviderProtocol,
) -> dict:
    """Authorize participant & generate short-lived presigned upload URL in S3/MinIO."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if actor_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the rental owner or renter can upload rental condition evidence.",
            status_code=403,
        )
    if rental.status == RentalStatus.CANCELLED.value:
        raise AnytimeError(
            code="RENTAL_CANCELLED",
            message="Cannot upload evidence for a cancelled rental.",
            status_code=409,
        )
    if stage == ConditionStage.POST_RETURN and rental.status not in (
        RentalStatus.ACTIVE.value,
        RentalStatus.RETURN_PENDING.value,
        RentalStatus.RETURNED.value,
        RentalStatus.COMPLETED.value,
        RentalStatus.DISPUTED.value,
    ):
        raise AnytimeError(
            code="INVALID_STATE_TRANSITION",
            message=(
                "POST_RETURN evidence cannot be submitted before rental is ACTIVE "
                f"(current: {rental.status})."
            ),
            status_code=409,
        )

    now = datetime.now(UTC)
    _assert_upload_rate_limit(db, user_id=actor_id, settings=settings, now=now)
    config = resolve_evidence_config(db)
    checkpoint = get_or_create_checkpoint(
        db, rental_id=rental.id, stage=stage, config=config
    )

    if checkpoint.locked_at is not None and not is_append_only:
        raise AnytimeError(
            code="CHECKPOINT_LOCKED",
            message=(
                f"{stage.value} checkpoint is locked. Submit additional evidence via an "
                "append-only dispute workflow."
            ),
            status_code=409,
        )

    if is_append_only:
        if dispute_id is None:
            raise AnytimeError(
                code="DISPUTE_REQUIRED_FOR_APPEND",
                message="Append-only evidence requires an active dispute_id.",
                status_code=400,
            )
        dispute = db.scalar(select(RentalDispute).where(RentalDispute.id == dispute_id))
        if dispute is None or dispute.rental_id != rental.id:
            raise AnytimeError(
                code="DISPUTE_NOT_FOUND",
                message="Linked dispute was not found for this rental.",
                status_code=404,
            )
        if dispute.status in (DisputeStatus.CLOSED.value, DisputeStatus.REJECTED.value):
            raise AnytimeError(
                code="DISPUTE_CLOSED",
                message="Cannot append evidence to a closed or rejected dispute.",
                status_code=409,
            )

    submitter_role = (
        EvidencePartyRole.OWNER if actor_id == rental.owner_id else EvidencePartyRole.RENTER
    )
    normalized_mime = _validate_media_and_quotas(
        db,
        checkpoint=checkpoint,
        user_id=actor_id,
        media_type=media_type,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        config=config,
        is_append_only=is_append_only,
    )

    safe_name = sanitize_filename(filename, normalized_mime)
    ext = _EXTENSION_BY_MIME[normalized_mime]
    evidence_id = uuid4()
    object_key = (
        f"evidence/{rental.id}/{stage.value.lower()}/{submitter_role.value.lower()}/"
        f"{evidence_id}{ext}"
    )
    expiry_seconds = min(
        config.upload_expiry_seconds, settings.storage_presigned_upload_expiry_seconds
    )

    storage.ensure_private_bucket()
    presigned = storage.generate_presigned_upload_url(
        object_key=object_key,
        content_type=normalized_mime,
        expires_seconds=expiry_seconds,
    )

    ev = RentalEvidence(
        id=evidence_id,
        rental_id=rental.id,
        checkpoint_id=checkpoint.id,
        submitted_by_user_id=actor_id,
        submitter_role=submitter_role.value,
        stage=stage.value,
        media_type=media_type.value,
        object_key=object_key,
        safe_filename=safe_name,
        mime_type=normalized_mime,
        file_size_bytes=file_size_bytes,
        upload_status=EvidenceUploadStatus.PENDING_UPLOAD.value,
        upload_expires_at=presigned.expires_at,
        captured_at=captured_at,
        description=description,
        condition_notes=condition_notes,
        accessories_notes=accessories_notes,
        visible_defects_notes=visible_defects_notes,
        is_append_only=is_append_only,
        is_locked=False,
    )
    db.add(ev)
    db.commit()

    return {
        "evidence_id": ev.id,
        "object_key": ev.object_key,
        "upload_url": presigned.url,
        "method": presigned.method,
        "required_headers": presigned.required_headers,
        "expires_at": presigned.expires_at,
        "upload_status": EvidenceUploadStatus(ev.upload_status),
    }


def presign_delivery_job_evidence_upload(
    db: Session,
    *,
    job_id: UUID,
    partner_id: UUID,
    media_type: ItemMediaType,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
    captured_at: datetime | None,
    description: str | None,
    visible_defects_notes: str | None,
    settings: Settings,
    storage: StorageProviderProtocol,
) -> dict:
    """Assigned Delivery Partner uploads transport incident/damage evidence for their job."""
    job = db.scalar(
        select(DeliveryJob)
        .options(selectinload(DeliveryJob.rental))
        .where(DeliveryJob.id == job_id)
    )
    if job is None or job.rental is None:
        raise AnytimeError(
            code="JOB_NOT_FOUND", message="Delivery job was not found.", status_code=404
        )
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned delivery partner can submit job incident evidence.",
            status_code=403,
        )

    stage = (
        ConditionStage.PRE_HANDOVER
        if job.leg_type == "PICKUP"
        else ConditionStage.POST_RETURN
    )
    now = datetime.now(UTC)
    _assert_upload_rate_limit(db, user_id=partner_id, settings=settings, now=now)
    config = resolve_evidence_config(db)
    checkpoint = get_or_create_checkpoint(
        db, rental_id=job.rental_id, stage=stage, config=config
    )

    normalized_mime = _validate_media_and_quotas(
        db,
        checkpoint=checkpoint,
        user_id=partner_id,
        media_type=media_type,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        config=config,
        is_append_only=False,
    )

    safe_name = sanitize_filename(filename, normalized_mime)
    ext = _EXTENSION_BY_MIME[normalized_mime]
    evidence_id = uuid4()
    object_key = (
        f"evidence/{job.rental_id}/{stage.value.lower()}/delivery_partner/"
        f"{job.id}/{evidence_id}{ext}"
    )
    expiry_seconds = min(
        config.upload_expiry_seconds, settings.storage_presigned_upload_expiry_seconds
    )

    storage.ensure_private_bucket()
    presigned = storage.generate_presigned_upload_url(
        object_key=object_key,
        content_type=normalized_mime,
        expires_seconds=expiry_seconds,
    )

    ev = RentalEvidence(
        id=evidence_id,
        rental_id=job.rental_id,
        checkpoint_id=checkpoint.id,
        delivery_job_id=job.id,
        submitted_by_user_id=partner_id,
        submitter_role=EvidencePartyRole.DELIVERY_PARTNER.value,
        stage=stage.value,
        media_type=media_type.value,
        object_key=object_key,
        safe_filename=safe_name,
        mime_type=normalized_mime,
        file_size_bytes=file_size_bytes,
        upload_status=EvidenceUploadStatus.PENDING_UPLOAD.value,
        upload_expires_at=presigned.expires_at,
        captured_at=captured_at,
        description=description,
        visible_defects_notes=visible_defects_notes,
        is_append_only=False,
        is_locked=False,
    )
    db.add(ev)
    db.commit()

    return {
        "evidence_id": ev.id,
        "object_key": ev.object_key,
        "upload_url": presigned.url,
        "method": presigned.method,
        "required_headers": presigned.required_headers,
        "expires_at": presigned.expires_at,
        "upload_status": EvidenceUploadStatus(ev.upload_status),
    }


def confirm_evidence_upload(
    db: Session,
    *,
    evidence_id: UUID,
    actor_id: UUID,
    description: str | None,
    condition_notes: str | None,
    accessories_notes: str | None,
    visible_defects_notes: str | None,
    mark_failed: bool,
    storage: StorageProviderProtocol,
) -> dict:
    """Confirm object exists in storage within size limits or record failed upload."""
    ev = db.scalar(
        select(RentalEvidence)
        .options(selectinload(RentalEvidence.checkpoint))
        .where(RentalEvidence.id == evidence_id)
        .with_for_update()
    )
    if ev is None:
        raise AnytimeError(
            code="EVIDENCE_NOT_FOUND", message="Evidence record not found.", status_code=404
        )
    if ev.submitted_by_user_id != actor_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the submitting user can confirm this evidence upload.",
            status_code=403,
        )
    if ev.upload_status == EvidenceUploadStatus.DELETED.value:
        raise AnytimeError(
            code="EVIDENCE_DELETED", message="Evidence has been deleted.", status_code=409
        )

    now = datetime.now(UTC)
    if description is not None:
        ev.description = description
    if condition_notes is not None:
        ev.condition_notes = condition_notes
    if accessories_notes is not None:
        ev.accessories_notes = accessories_notes
    if visible_defects_notes is not None:
        ev.visible_defects_notes = visible_defects_notes

    if mark_failed:
        ev.upload_status = EvidenceUploadStatus.FAILED.value
        db.commit()
        return serialize_evidence(ev)

    if ev.upload_status == EvidenceUploadStatus.UPLOADED.value:
        db.commit()
        return serialize_evidence(ev)

    if ensure_utc(ev.upload_expires_at) <= now:
        ev.upload_status = EvidenceUploadStatus.EXPIRED.value
        db.commit()
        raise AnytimeError(
            code="UPLOAD_URL_EXPIRED",
            message="Upload URL expired before completion confirmation.",
            status_code=400,
        )

    config = resolve_evidence_config(db)
    stat = storage.head_object(object_key=ev.object_key)
    if stat is None or stat.content_length <= 0:
        raise AnytimeError(
            code="UPLOAD_OBJECT_MISSING",
            message="Uploaded media file was not found in private storage.",
            status_code=400,
        )
    if stat.content_length > config.max_file_size_bytes:
        storage.delete_object(object_key=ev.object_key)
        ev.upload_status = EvidenceUploadStatus.FAILED.value
        db.commit()
        raise AnytimeError(
            code="FILE_SIZE_LIMIT_EXCEEDED",
            message="Uploaded object exceeded maximum permitted file size.",
            status_code=400,
        )

    ev.file_size_bytes = stat.content_length
    ev.upload_status = EvidenceUploadStatus.UPLOADED.value
    ev.uploaded_at = now
    db.commit()
    return serialize_evidence(ev)


def delete_evidence_before_lock(
    db: Session,
    *,
    evidence_id: UUID,
    actor_id: UUID,
    storage: StorageProviderProtocol,
) -> dict:
    """Allow submitter to delete own evidence ONLY before checkpoint lock."""
    ev = db.scalar(
        select(RentalEvidence)
        .options(selectinload(RentalEvidence.checkpoint))
        .where(RentalEvidence.id == evidence_id)
        .with_for_update()
    )
    if ev is None:
        raise AnytimeError(
            code="EVIDENCE_NOT_FOUND", message="Evidence record not found.", status_code=404
        )
    if ev.submitted_by_user_id != actor_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="You cannot delete another party's condition evidence.",
            status_code=403,
        )
    if (
        ev.is_locked
        or ev.is_append_only
        or (ev.checkpoint is not None and ev.checkpoint.locked_at is not None)
    ):
        raise AnytimeError(
            code="EVIDENCE_LOCKED",
            message="Evidence belongs to a locked checkpoint or dispute and cannot be deleted.",
            status_code=409,
        )

    ev.upload_status = EvidenceUploadStatus.DELETED.value
    ev.deleted_at = datetime.now(UTC)
    storage.delete_object(object_key=ev.object_key)
    db.commit()
    return serialize_evidence(ev)


def get_evidence_download_url(
    db: Session,
    *,
    evidence_id: UUID,
    viewer_id: UUID,
    is_admin: bool,
    settings: Settings,
    storage: StorageProviderProtocol,
) -> dict:
    """Authorize viewer strictly and mint a short-lived signed download URL."""
    ev = db.scalar(select(RentalEvidence).where(RentalEvidence.id == evidence_id))
    if ev is None or ev.upload_status == EvidenceUploadStatus.DELETED.value:
        raise AnytimeError(
            code="EVIDENCE_NOT_FOUND", message="Evidence record not found.", status_code=404
        )
    if ev.upload_status != EvidenceUploadStatus.UPLOADED.value:
        raise AnytimeError(
            code="EVIDENCE_NOT_UPLOADED",
            message="Evidence upload has not been completed.",
            status_code=400,
        )

    rental = db.scalar(select(Rental).where(Rental.id == ev.rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Linked rental not found.", status_code=404
        )

    if not is_admin:
        is_participant = viewer_id in (rental.owner_id, rental.renter_id)
        is_assigned_partner_own_incident = (
            ev.submitted_by_user_id == viewer_id
            and ev.delivery_job_id is not None
            and db.scalar(
                select(DeliveryJob.id).where(
                    DeliveryJob.id == ev.delivery_job_id,
                    DeliveryJob.assigned_partner_id == viewer_id,
                )
            )
            is not None
        )
        if not is_participant and not is_assigned_partner_own_incident:
            raise AnytimeError(
                code="FORBIDDEN",
                message="You are not authorized to access this private condition evidence.",
                status_code=403,
            )

    signed = storage.generate_presigned_download_url(
        object_key=ev.object_key,
        expires_seconds=settings.storage_presigned_download_expiry_seconds,
    )
    return {
        "evidence_id": ev.id,
        "download_url": signed.url,
        "expires_at": signed.expires_at,
    }


def list_rental_checkpoints(
    db: Session,
    *,
    rental_id: UUID,
    viewer_id: UUID,
    is_admin: bool,
) -> list[dict]:
    """List PRE_HANDOVER and POST_RETURN checkpoints for Rental participants or Admin."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id))
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if not is_admin and viewer_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only rental participants or Admin can view rental evidence checkpoints.",
            status_code=403,
        )

    config = resolve_evidence_config(db)
    get_or_create_checkpoint(
        db, rental_id=rental.id, stage=ConditionStage.PRE_HANDOVER, config=config
    )
    get_or_create_checkpoint(
        db, rental_id=rental.id, stage=ConditionStage.POST_RETURN, config=config
    )
    db.commit()
    refreshed = list(
        db.scalars(
            select(RentalEvidenceCheckpoint)
            .options(selectinload(RentalEvidenceCheckpoint.evidence_items))
            .where(RentalEvidenceCheckpoint.rental_id == rental.id)
            .order_by(RentalEvidenceCheckpoint.stage.asc())
        ).all()
    )
    return [serialize_checkpoint(cp, config=config) for cp in refreshed]


def list_job_partner_evidence(
    db: Session,
    *,
    job_id: UUID,
    partner_id: UUID,
) -> list[dict]:
    """Return strictly the delivery partner's own transport incident evidence for this job."""
    job = db.scalar(select(DeliveryJob).where(DeliveryJob.id == job_id))
    if job is None:
        raise AnytimeError(
            code="JOB_NOT_FOUND", message="Delivery job was not found.", status_code=404
        )
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the assigned partner can access incident evidence for this job.",
            status_code=403,
        )
    items = list(
        db.scalars(
            select(RentalEvidence)
            .where(
                RentalEvidence.delivery_job_id == job.id,
                RentalEvidence.submitted_by_user_id == partner_id,
                RentalEvidence.upload_status != EvidenceUploadStatus.DELETED.value,
            )
            .order_by(RentalEvidence.created_at.desc())
        ).all()
    )
    return [serialize_evidence(ev) for ev in items]


def confirm_evidence_checkpoint(
    db: Session,
    *,
    rental_id: UUID,
    stage: ConditionStage,
    actor_id: UUID,
) -> dict:
    """Confirm party's condition evidence submission against configured photo minimum."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id).with_for_update())
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if actor_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only rental participants can confirm condition evidence checkpoints.",
            status_code=403,
        )

    config = resolve_evidence_config(db)
    checkpoint = get_or_create_checkpoint(
        db, rental_id=rental.id, stage=stage, config=config
    )
    if checkpoint.locked_at is not None:
        raise AnytimeError(
            code="CHECKPOINT_LOCKED",
            message=f"{stage.value} evidence checkpoint is already locked.",
            status_code=409,
        )

    is_owner = actor_id == rental.owner_id
    role_val = EvidencePartyRole.OWNER.value if is_owner else EvidencePartyRole.RENTER.value
    uploaded_photos = (
        db.scalar(
            select(func.count(RentalEvidence.id)).where(
                RentalEvidence.checkpoint_id == checkpoint.id,
                RentalEvidence.submitted_by_user_id == actor_id,
                RentalEvidence.submitter_role == role_val,
                RentalEvidence.media_type == ItemMediaType.IMAGE.value,
                RentalEvidence.upload_status == EvidenceUploadStatus.UPLOADED.value,
                RentalEvidence.is_append_only.is_(False),
            )
        )
        or 0
    )
    if uploaded_photos < config.min_photo_count:
        raise AnytimeError(
            code="INSUFFICIENT_EVIDENCE",
            message=(
                f"At least {config.min_photo_count} uploaded photo(s) required before "
                "confirming this checkpoint."
            ),
            status_code=400,
        )

    now = datetime.now(UTC)
    if is_owner:
        checkpoint.owner_submitted_at = checkpoint.owner_submitted_at or now
    else:
        checkpoint.renter_submitted_at = checkpoint.renter_submitted_at or now

    if checkpoint.owner_submitted_at and checkpoint.renter_submitted_at:
        checkpoint.status = EvidenceCheckpointStatus.SUBMITTED.value

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=RentalEventType.EVIDENCE_CHECKPOINT_SUBMITTED.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={"stage": stage.value, "submitter_role": role_val},
        )
    )
    db.commit()

    reloaded = db.scalar(
        select(RentalEvidenceCheckpoint)
        .options(selectinload(RentalEvidenceCheckpoint.evidence_items))
        .where(RentalEvidenceCheckpoint.id == checkpoint.id)
    )
    assert reloaded is not None
    return serialize_checkpoint(reloaded, config=config)


def record_missing_evidence_exception(
    db: Session,
    *,
    rental_id: UUID,
    stage: ConditionStage,
    actor_id: UUID,
    reason: EvidenceMissingReason,
    notes: str,
) -> dict:
    """Explicitly record missing/refused/failed evidence instead of fabricating completion."""
    rental = db.scalar(select(Rental).where(Rental.id == rental_id).with_for_update())
    if rental is None:
        raise AnytimeError(
            code="RENTAL_NOT_FOUND", message="Rental was not found.", status_code=404
        )
    if actor_id not in (rental.owner_id, rental.renter_id):
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only rental participants can record a checkpoint exception.",
            status_code=403,
        )

    config = resolve_evidence_config(db)
    checkpoint = get_or_create_checkpoint(
        db, rental_id=rental.id, stage=stage, config=config
    )
    if checkpoint.locked_at is not None:
        raise AnytimeError(
            code="CHECKPOINT_LOCKED",
            message="Checkpoint is already locked.",
            status_code=409,
        )

    checkpoint.status = EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    checkpoint.exception_reason = reason.value
    checkpoint.exception_reported_by_user_id = actor_id
    checkpoint.exception_notes = notes.strip()

    db.add(
        RentalEvent(
            rental_id=rental.id,
            actor_id=actor_id,
            event_type=RentalEventType.EVIDENCE_MISSING_EXCEPTION.value,
            from_status=rental.status,
            to_status=rental.status,
            metadata_json={"stage": stage.value, "reason": reason.value},
        )
    )
    db.commit()

    reloaded = db.scalar(
        select(RentalEvidenceCheckpoint)
        .options(selectinload(RentalEvidenceCheckpoint.evidence_items))
        .where(RentalEvidenceCheckpoint.id == checkpoint.id)
    )
    assert reloaded is not None
    return serialize_checkpoint(reloaded, config=config)


def sync_checkpoint_on_handover(
    db: Session,
    *,
    rental: Rental,
    stage: ConditionStage,
    actor_id: UUID,
    now: datetime,
) -> None:
    """Lock checkpoint on handover without ever fabricating missing submissions."""
    config = resolve_evidence_config(db)
    checkpoint = get_or_create_checkpoint(
        db, rental_id=rental.id, stage=stage, config=config
    )
    if checkpoint.locked_at is not None:
        return

    checkpoint.locked_at = now
    for item in db.scalars(
        select(RentalEvidence).where(
            RentalEvidence.checkpoint_id == checkpoint.id,
            RentalEvidence.is_append_only.is_(False),
        )
    ).all():
        item.is_locked = True

    owner_ok = checkpoint.owner_submitted_at is not None
    renter_ok = checkpoint.renter_submitted_at is not None
    if owner_ok and renter_ok:
        checkpoint.status = EvidenceCheckpointStatus.LOCKED.value
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.EVIDENCE_CHECKPOINT_LOCKED.value,
                from_status=rental.status,
                to_status=rental.status,
                metadata_json={"stage": stage.value},
            )
        )
    else:
        checkpoint.status = EvidenceCheckpointStatus.MISSING_EXCEPTION.value
        if not checkpoint.exception_reason:
            if not owner_ok and renter_ok:
                checkpoint.exception_reason = EvidenceMissingReason.OWNER_MISSING.value
            elif owner_ok and not renter_ok:
                checkpoint.exception_reason = EvidenceMissingReason.RENTER_MISSING.value
            else:
                checkpoint.exception_reason = EvidenceMissingReason.PARTY_REFUSED.value
        db.add(
            RentalEvent(
                rental_id=rental.id,
                actor_id=actor_id,
                event_type=RentalEventType.EVIDENCE_MISSING_EXCEPTION.value,
                from_status=rental.status,
                to_status=rental.status,
                metadata_json={
                    "stage": stage.value,
                    "reason": checkpoint.exception_reason,
                    "owner_submitted": owner_ok,
                    "renter_submitted": renter_ok,
                },
            )
        )


def cancel_checkpoints_for_rental(db: Session, *, rental: Rental) -> None:
    """Mark open checkpoints CANCELLED when a rental is cancelled prior to handover."""
    checkpoints = list(
        db.scalars(
            select(RentalEvidenceCheckpoint).where(
                RentalEvidenceCheckpoint.rental_id == rental.id,
                RentalEvidenceCheckpoint.locked_at.is_(None),
            )
        ).all()
    )
    for cp in checkpoints:
        cp.status = EvidenceCheckpointStatus.CANCELLED.value
        cp.exception_reason = EvidenceMissingReason.CANCELLED_BEFORE_HANDOVER.value


def cleanup_expired_evidence_uploads(
    db: Session, *, storage: StorageProviderProtocol
) -> int:
    """Mark expired incomplete uploads as EXPIRED and delete any orphaned storage object."""
    now = datetime.now(UTC)
    expired_rows = list(
        db.scalars(
            select(RentalEvidence).where(
                RentalEvidence.upload_status == EvidenceUploadStatus.PENDING_UPLOAD.value,
                RentalEvidence.upload_expires_at <= now,
            )
        ).all()
    )
    for row in expired_rows:
        row.upload_status = EvidenceUploadStatus.EXPIRED.value
        storage.delete_object(object_key=row.object_key)
    if expired_rows:
        db.commit()
    return len(expired_rows)
