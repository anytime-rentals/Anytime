"""Identity, email, phone, and delivery partner verification service with private MinIO docs."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import (
    AdminPermissionScope,
    DeliveryApprovalStatus,
    NotificationCategory,
    SecurityEventSeverity,
    UserRole,
    VerificationScope,
    VerificationStatus,
)
from app.core.exceptions import AnytimeError
from app.models import AdminAuditLog, DeliveryPartnerProfile, User, UserVerification
from app.modules.auth.security_service import enforce_rate_limit, record_security_event
from app.modules.notifications.service import create_notification
from app.modules.rentals.security_utils import (
    generate_six_digit_code,
    hash_verification_code,
    verify_code_hash,
)
from app.schemas import (
    AdminVerificationDecisionRequest,
    AdminVerificationDocumentUrlOut,
    ContactVerifyAckOut,
    UserVerificationOut,
    VerificationPresignOut,
    VerificationPresignRequest,
    VerificationSubmitRequest,
)
from app.services.redis_service import cache_delete, cache_get_json, cache_set_json
from app.services.storage import StorageProviderProtocol, validate_image_bytes

_ALLOWED_DOC_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


def serialize_verification(v: UserVerification) -> UserVerificationOut:
    return UserVerificationOut(
        id=v.id,
        user_id=v.user_id,
        verification_scope=VerificationScope(v.verification_scope),
        status=VerificationStatus(v.status),
        document_type=v.document_type,
        has_document=bool(v.document_object_key and not v.purged_at),
        submitted_note=v.submitted_note,
        rejection_reason=v.rejection_reason,
        reviewed_at=ensure_utc(v.reviewed_at) if v.reviewed_at else None,
        retention_expires_at=(
            ensure_utc(v.retention_expires_at) if v.retention_expires_at else None
        ),
        created_at=ensure_utc(v.created_at),
        updated_at=ensure_utc(v.updated_at),
    )


def list_my_verifications(db: Session, *, auth_ctx: AuthContext) -> list[UserVerificationOut]:
    rows = list(
        db.scalars(
            select(UserVerification)
            .where(UserVerification.user_id == auth_ctx.user.id)
            .order_by(UserVerification.created_at.desc())
        ).all()
    )
    return [serialize_verification(v) for v in rows]


def request_contact_verification(
    db: Session,
    *,
    auth_ctx: AuthContext,
    scope: str,
    settings: Settings,
) -> ContactVerifyAckOut:
    """Issue a 6-digit account contact verification code scoped strictly to Email or Phone."""
    enforce_rate_limit(
        scope=f"contact_verify:{scope}",
        identifier=str(auth_ctx.user.id),
        limit=5,
        window_seconds=300,
        settings=settings,
        db=db,
        user_id=auth_ctx.user.id,
    )
    if scope == "PHONE" and not auth_ctx.user.phone:
        raise AnytimeError(
            code="PHONE_NOT_SET",
            message="Add a phone number to your profile before requesting phone verification.",
            status_code=422,
        )

    code = generate_six_digit_code(6)
    salt = secrets.token_hex(16)
    digest = hash_verification_code(
        scope_id=auth_ctx.user.id,
        purpose=f"CONTACT:{scope}",
        salt=salt,
        code=code,
        secret_key=settings.jwt_secret_key,
    )
    cache_set_json(
        f"contact_verify:{auth_ctx.user.id}:{scope}",
        {"salt": salt, "hash": digest, "attempts": 0},
        ttl_seconds=300,
        settings=settings,
    )
    expires_at = datetime.now(UTC) + timedelta(seconds=300)
    dev_code = (
        code if settings.app_env in ("development", "test") and settings.expose_dev_otp else None
    )
    return ContactVerifyAckOut(
        scope="EMAIL" if scope == "EMAIL" else "PHONE",
        expires_at=expires_at,
        dev_code=dev_code,
        message=f"Verification code generated for {scope.lower()} confirmation.",
    )


def confirm_contact_verification(
    db: Session,
    *,
    auth_ctx: AuthContext,
    scope: str,
    code: str,
    settings: Settings,
) -> UserVerificationOut:
    cache_key = f"contact_verify:{auth_ctx.user.id}:{scope}"
    rec = cache_get_json(cache_key, settings=settings)
    if not rec:
        raise AnytimeError(
            code="VERIFICATION_CODE_EXPIRED",
            message="Verification code is missing or expired.",
            status_code=400,
        )
    if int(rec.get("attempts", 0)) >= 5:
        cache_delete(cache_key, settings=settings)
        raise AnytimeError(
            code="ATTEMPTS_EXCEEDED",
            message="Maximum verification attempts exceeded. Request a new code.",
            status_code=429,
        )
    valid = verify_code_hash(
        scope_id=auth_ctx.user.id,
        purpose=f"CONTACT:{scope}",
        salt=str(rec["salt"]),
        candidate_code=code,
        expected_hash=str(rec["hash"]),
        secret_key=settings.jwt_secret_key,
    )
    if not valid:
        rec["attempts"] = int(rec.get("attempts", 0)) + 1
        cache_set_json(cache_key, rec, ttl_seconds=300, settings=settings)
        raise AnytimeError(
            code="INVALID_VERIFICATION_CODE",
            message="Incorrect verification code.",
            status_code=400,
        )

    cache_delete(cache_key, settings=settings)
    now = datetime.now(UTC)
    if scope == "EMAIL":
        auth_ctx.user.email_verified = True
        auth_ctx.user.is_verified = True
    else:
        auth_ctx.user.phone_verified = True

    ver = UserVerification(
        user_id=auth_ctx.user.id,
        verification_scope=scope,
        status=VerificationStatus.APPROVED.value,
        reviewed_at=now,
    )
    db.add(ver)
    create_notification(
        db,
        user_id=auth_ctx.user.id,
        category=NotificationCategory.VERIFICATION_STATUS,
        title=f"{scope.title()} Verified",
        body=f"Your {scope.lower()} verification is now approved.",
        entity_type="user_verification",
        entity_id=str(ver.id),
    )
    db.commit()
    db.refresh(ver)
    cache_delete(f"public_profile:{auth_ctx.user.id}", settings=settings)
    return serialize_verification(ver)


def presign_identity_document(
    db: Session,
    *,
    auth_ctx: AuthContext,
    payload: VerificationPresignRequest,
    settings: Settings,
    storage: StorageProviderProtocol,
) -> VerificationPresignOut:
    """Create verification record and issue short-lived private MinIO PUT URL."""
    enforce_rate_limit(
        scope="kyc_presign",
        identifier=str(auth_ctx.user.id),
        limit=10,
        window_seconds=300,
        settings=settings,
        db=db,
        user_id=auth_ctx.user.id,
    )
    scope = (
        VerificationScope.DELIVERY_PARTNER.value
        if payload.document_type == "PARTNER_ID"
        and UserRole.DELIVERY_PARTNER in auth_ctx.roles
        else VerificationScope.IDENTITY.value
    )
    existing = db.scalar(
        select(UserVerification)
        .where(
            UserVerification.user_id == auth_ctx.user.id,
            UserVerification.verification_scope == scope,
        )
        .order_by(UserVerification.created_at.desc())
    )
    if existing is not None and existing.status in (
        VerificationStatus.UNDER_REVIEW.value,
        VerificationStatus.APPROVED.value,
    ):
        raise AnytimeError(
            code="VERIFICATION_LOCKED",
            message=f"Verification is already {existing.status}.",
            status_code=409,
        )

    ext = _ALLOWED_DOC_EXT[payload.mime_type]
    safe_stem = Path(payload.filename).name.replace("..", "")[:40]
    _ = safe_stem
    object_key = f"identity-verifications/{auth_ctx.user.id}/{uuid4()}{ext}"
    storage.ensure_private_bucket()
    presigned = storage.generate_presigned_upload_url(
        object_key=object_key,
        content_type=payload.mime_type,
        expires_seconds=settings.storage_presigned_upload_expiry_seconds,
    )

    ver = UserVerification(
        user_id=auth_ctx.user.id,
        verification_scope=scope,
        status=VerificationStatus.NOT_STARTED.value,
        document_type=payload.document_type,
        document_object_key=object_key,
        document_mime_type=payload.mime_type,
        document_size_bytes=payload.file_size_bytes,
        retention_expires_at=datetime.now(UTC) + timedelta(days=settings.kyc_retention_days),
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)

    return VerificationPresignOut(
        verification_id=ver.id,
        upload_url=presigned.url,
        expires_at=presigned.expires_at,
        required_headers=presigned.required_headers,
    )


def submit_identity_verification(
    db: Session,
    *,
    auth_ctx: AuthContext,
    payload: VerificationSubmitRequest,
    storage: StorageProviderProtocol,
    settings: Settings,
) -> UserVerificationOut:
    """Confirm private KYC upload signature and submit for Admin trust moderation."""
    ver = db.scalar(select(UserVerification).where(UserVerification.id == payload.verification_id))
    if ver is None or ver.user_id != auth_ctx.user.id:
        raise AnytimeError(
            code="VERIFICATION_NOT_FOUND",
            message="Verification record not found.",
            status_code=404,
        )
    if ver.status not in (
        VerificationStatus.NOT_STARTED.value,
        VerificationStatus.REJECTED.value,
        VerificationStatus.RESUBMISSION_REQUIRED.value,
    ):
        raise AnytimeError(
            code="INVALID_VERIFICATION_STATE",
            message=f"Verification cannot be submitted from status {ver.status}.",
            status_code=409,
        )
    if not ver.document_object_key:
        raise AnytimeError(
            code="DOCUMENT_REQUIRED",
            message="Upload a supporting verification document first.",
            status_code=422,
        )

    stat = storage.head_object(object_key=ver.document_object_key)
    if stat is None or stat.content_length <= 0 or stat.content_length > 5242880:
        raise AnytimeError(
            code="UPLOAD_OBJECT_MISSING",
            message="Verification document upload is missing or exceeds 5MB limit.",
            status_code=400,
        )

    fetched = storage.get_object_bytes(object_key=ver.document_object_key)
    if fetched is None:
        raise AnytimeError(
            code="UPLOAD_OBJECT_MISSING",
            message="Uploaded verification file could not be inspected.",
            status_code=400,
        )
    content, _ = fetched
    if ver.document_mime_type == "application/pdf":
        if not content.startswith(b"%PDF-"):
            storage.delete_object(object_key=ver.document_object_key)
            raise AnytimeError(
                code="INVALID_PDF_SIGNATURE",
                message="Uploaded document does not have a valid PDF signature.",
                status_code=422,
            )
    else:
        validate_image_bytes(
            content,
            expected_mime=ver.document_mime_type,
            max_bytes=5242880,
        )

    ver.status = VerificationStatus.PENDING.value
    ver.submitted_note = payload.submitted_note.strip() if payload.submitted_note else None
    ver.rejection_reason = None
    ver.document_size_bytes = stat.content_length
    ver.retention_expires_at = datetime.now(UTC) + timedelta(days=settings.kyc_retention_days)

    create_notification(
        db,
        user_id=auth_ctx.user.id,
        category=NotificationCategory.VERIFICATION_STATUS,
        title="Verification Submitted",
        body="Your identity verification submission is queued for Trust & Safety review.",
        entity_type="user_verification",
        entity_id=str(ver.id),
    )
    db.commit()
    db.refresh(ver)
    return serialize_verification(ver)


def admin_list_verifications(
    db: Session,
    *,
    status_filter: VerificationStatus | None = None,
    scope_filter: VerificationScope | None = None,
) -> list[UserVerificationOut]:
    stmt = select(UserVerification).order_by(UserVerification.created_at.desc()).limit(200)
    if status_filter is not None:
        stmt = stmt.where(UserVerification.status == status_filter.value)
    if scope_filter is not None:
        stmt = stmt.where(UserVerification.verification_scope == scope_filter.value)
    return [serialize_verification(v) for v in db.scalars(stmt).all()]


def admin_get_verification_document_url(
    db: Session,
    *,
    verification_id: UUID,
    admin_auth: AuthContext,
    reason: str,
    storage: StorageProviderProtocol,
    settings: Settings,
) -> AdminVerificationDocumentUrlOut:
    """Issue strictly short-lived (60s) presigned read URL with mandatory reason + audit trail."""
    ver = db.scalar(select(UserVerification).where(UserVerification.id == verification_id))
    if ver is None or not ver.document_object_key or ver.purged_at is not None:
        raise AnytimeError(
            code="DOCUMENT_NOT_FOUND",
            message="Verification document is not available or has been purged.",
            status_code=404,
        )

    presigned = storage.generate_presigned_download_url(
        object_key=ver.document_object_key,
        expires_seconds=min(60, settings.storage_presigned_download_expiry_seconds),
    )
    scope_label = (
        admin_auth.admin_scopes[0].value
        if admin_auth.admin_scopes
        else AdminPermissionScope.SUPER_ADMIN.value
    )
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_auth.user.id,
            action="KYC_DOCUMENT_ACCESSED",
            entity_type="user_verification",
            entity_id=str(ver.id),
            permission_scope=scope_label,
            reason=reason.strip(),
            metadata_json={"target_user_id": str(ver.user_id)},
        )
    )
    record_security_event(
        db,
        event_type="SENSITIVE_KYC_ACCESSED",
        severity=SecurityEventSeverity.WARN,
        user_id=admin_auth.user.id,
        details={
            "verification_id": str(ver.id),
            "target_user_id": str(ver.user_id),
            "reason": reason.strip(),
        },
    )
    db.commit()
    return AdminVerificationDocumentUrlOut(
        verification_id=ver.id,
        download_url=presigned.url,
        expires_at=presigned.expires_at,
    )


def admin_decide_verification(
    db: Session,
    *,
    verification_id: UUID,
    admin_auth: AuthContext,
    payload: AdminVerificationDecisionRequest,
    settings: Settings,
) -> UserVerificationOut:
    ver = db.scalar(select(UserVerification).where(UserVerification.id == verification_id))
    if ver is None:
        raise AnytimeError(
            code="VERIFICATION_NOT_FOUND",
            message="Verification record not found.",
            status_code=404,
        )
    if payload.status in ("REJECTED", "RESUBMISSION_REQUIRED") and not (
        payload.rejection_reason and payload.rejection_reason.strip()
    ):
        raise AnytimeError(
            code="REJECTION_REASON_REQUIRED",
            message="Rejection or resubmission requires a clear rejection reason.",
            status_code=422,
        )

    now = datetime.now(UTC)
    prev_status = ver.status
    ver.status = payload.status
    ver.rejection_reason = (
        payload.rejection_reason.strip() if payload.rejection_reason else None
    )
    ver.reviewer_admin_id = admin_auth.user.id
    ver.reviewed_at = now

    target_user = db.scalar(select(User).where(User.id == ver.user_id))
    if target_user is not None and payload.status == "APPROVED":
        target_user.is_verified = True
        if ver.verification_scope == VerificationScope.DELIVERY_PARTNER.value:
            dp = db.scalar(
                select(DeliveryPartnerProfile).where(
                    DeliveryPartnerProfile.user_id == target_user.id
                )
            )
            if dp is not None:
                dp.approval_status = DeliveryApprovalStatus.APPROVED.value
                dp.approved_at = now
                dp.approved_by_admin_id = admin_auth.user.id
                dp.rejection_reason = None

    scope_label = (
        admin_auth.admin_scopes[0].value
        if admin_auth.admin_scopes
        else AdminPermissionScope.SUPER_ADMIN.value
    )
    db.add(
        AdminAuditLog(
            actor_admin_id=admin_auth.user.id,
            action="VERIFICATION_DECIDED",
            entity_type="user_verification",
            entity_id=str(ver.id),
            permission_scope=scope_label,
            reason=payload.note or payload.rejection_reason,
            metadata_json={
                "from_status": prev_status,
                "to_status": payload.status,
                "scope": ver.verification_scope,
                "target_user_id": str(ver.user_id),
            },
        )
    )
    create_notification(
        db,
        user_id=ver.user_id,
        category=NotificationCategory.VERIFICATION_STATUS,
        title=f"Verification {payload.status.replace('_', ' ').title()}",
        body=(
            f"Your {ver.verification_scope.lower()} verification is "
            f"{payload.status.replace('_', ' ').lower()}."
            + (f" Reason: {ver.rejection_reason}" if ver.rejection_reason else "")
        ),
        entity_type="user_verification",
        entity_id=str(ver.id),
        dedupe_key=f"ver:{ver.id}:{payload.status}",
    )
    db.commit()
    db.refresh(ver)
    cache_delete(f"public_profile:{ver.user_id}", settings=settings)
    return serialize_verification(ver)
