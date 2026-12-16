from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import ConditionStage, UserRole
from app.database import get_db
from app.modules.evidence_disputes.dispute_service import (
    add_dispute_message,
    attach_dispute_evidence,
    create_dispute,
    get_dispute_detail,
    list_disputes_for_user,
)
from app.modules.evidence_disputes.evidence_service import (
    confirm_evidence_checkpoint,
    confirm_evidence_upload,
    delete_evidence_before_lock,
    get_evidence_download_url,
    list_job_partner_evidence,
    list_rental_checkpoints,
    presign_delivery_job_evidence_upload,
    presign_rental_evidence_upload,
    record_missing_evidence_exception,
)
from app.modules.evidence_disputes.review_service import (
    create_rental_review,
    list_public_reviews_for_item,
    list_public_reviews_for_user,
    list_reviews_for_rental,
    report_review,
)
from app.schemas import (
    DisputeAttachEvidenceRequest,
    DisputeCreateRequest,
    DisputeMessageCreateRequest,
    DisputeOut,
    EvidenceCheckpointExceptionRequest,
    EvidenceConfirmRequest,
    EvidenceDownloadUrlOut,
    EvidencePresignOut,
    EvidencePresignRequest,
    RentalEvidenceCheckpointOut,
    RentalEvidenceOut,
    RentalReviewCreateRequest,
    RentalReviewOut,
    ReviewReportCreateRequest,
    ReviewReportOut,
)
from app.services.storage import StorageProviderProtocol, get_storage_provider

evidence_router = APIRouter(prefix="/evidence", tags=["evidence"])
reviews_router = APIRouter(prefix="/reviews", tags=["reviews"])
disputes_router = APIRouter(prefix="/disputes", tags=["disputes"])

_MARKETPLACE_ROLES = require_roles(UserRole.OWNER, UserRole.RENTER)
_EVIDENCE_PARTICIPANT_ROLES = require_roles(
    UserRole.OWNER,
    UserRole.RENTER,
    UserRole.ADMIN,
)
_MEDIA_ACCESS_ROLES = require_roles(
    UserRole.OWNER,
    UserRole.RENTER,
    UserRole.DELIVERY_PARTNER,
    UserRole.ADMIN,
)


def get_storage_dep(
    settings: Annotated[Settings, Depends(get_settings)],
) -> StorageProviderProtocol:
    """FastAPI dependency returning active private object storage backend."""
    return get_storage_provider(settings)


# ---------------------------------------------------------------------------
# Condition Evidence Endpoints
# ---------------------------------------------------------------------------


@evidence_router.get(
    "/rentals/{rental_id}/checkpoints",
    response_model=list[RentalEvidenceCheckpointOut],
)
def get_rental_evidence_checkpoints(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_EVIDENCE_PARTICIPANT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalEvidenceCheckpointOut]:
    """Retrieve PRE_HANDOVER & POST_RETURN evidence checkpoints for Owner/Renter/Admin."""
    return [
        RentalEvidenceCheckpointOut.model_validate(cp)
        for cp in list_rental_checkpoints(
            db,
            rental_id=rental_id,
            viewer_id=auth_ctx.user.id,
            is_admin=UserRole.ADMIN in auth_ctx.roles,
        )
    ]


@evidence_router.post(
    "/rentals/{rental_id}/uploads/presign",
    response_model=EvidencePresignOut,
    status_code=status.HTTP_201_CREATED,
)
def post_presign_rental_evidence(
    rental_id: UUID,
    payload: EvidencePresignRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> EvidencePresignOut:
    """Generate short-lived presigned upload URL for private rental condition evidence."""
    return EvidencePresignOut.model_validate(
        presign_rental_evidence_upload(
            db,
            rental_id=rental_id,
            actor_id=auth_ctx.user.id,
            stage=payload.stage,
            media_type=payload.media_type,
            filename=payload.filename,
            mime_type=payload.mime_type,
            file_size_bytes=payload.file_size_bytes,
            captured_at=payload.captured_at,
            description=payload.description,
            condition_notes=payload.condition_notes,
            accessories_notes=payload.accessories_notes,
            visible_defects_notes=payload.visible_defects_notes,
            is_append_only=payload.is_append_only,
            dispute_id=payload.dispute_id,
            settings=settings,
            storage=storage,
        )
    )


@evidence_router.post(
    "/delivery-jobs/{job_id}/uploads/presign",
    response_model=EvidencePresignOut,
    status_code=status.HTTP_201_CREATED,
)
def post_presign_delivery_evidence(
    job_id: UUID,
    payload: EvidencePresignRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> EvidencePresignOut:
    """Assigned Delivery Partner requests upload URL for transport incident evidence."""
    return EvidencePresignOut.model_validate(
        presign_delivery_job_evidence_upload(
            db,
            job_id=job_id,
            partner_id=auth_ctx.user.id,
            media_type=payload.media_type,
            filename=payload.filename,
            mime_type=payload.mime_type,
            file_size_bytes=payload.file_size_bytes,
            captured_at=payload.captured_at,
            description=payload.description,
            visible_defects_notes=payload.visible_defects_notes,
            settings=settings,
            storage=storage,
        )
    )


@evidence_router.get(
    "/delivery-jobs/{job_id}",
    response_model=list[RentalEvidenceOut],
)
def get_delivery_job_partner_evidence(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalEvidenceOut]:
    """List strictly the partner's own transport incident evidence for an assigned job."""
    return [
        RentalEvidenceOut.model_validate(ev)
        for ev in list_job_partner_evidence(
            db, job_id=job_id, partner_id=auth_ctx.user.id
        )
    ]


@evidence_router.post("/{evidence_id}/confirm", response_model=RentalEvidenceOut)
def post_confirm_evidence_upload(
    evidence_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MEDIA_ACCESS_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
    payload: EvidenceConfirmRequest | None = None,
) -> RentalEvidenceOut:
    """Verify object exists in S3/MinIO within configured size limits or record failure."""
    req = payload or EvidenceConfirmRequest()
    return RentalEvidenceOut.model_validate(
        confirm_evidence_upload(
            db,
            evidence_id=evidence_id,
            actor_id=auth_ctx.user.id,
            description=req.description,
            condition_notes=req.condition_notes,
            accessories_notes=req.accessories_notes,
            visible_defects_notes=req.visible_defects_notes,
            mark_failed=req.mark_failed,
            storage=storage,
        )
    )


@evidence_router.get("/{evidence_id}/download-url", response_model=EvidenceDownloadUrlOut)
def get_signed_evidence_download_url(
    evidence_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MEDIA_ACCESS_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> EvidenceDownloadUrlOut:
    """Mint short-lived signed download URL after strict authorization verification."""
    return EvidenceDownloadUrlOut.model_validate(
        get_evidence_download_url(
            db,
            evidence_id=evidence_id,
            viewer_id=auth_ctx.user.id,
            is_admin=UserRole.ADMIN in auth_ctx.roles,
            settings=settings,
            storage=storage,
        )
    )


@evidence_router.delete("/{evidence_id}", response_model=RentalEvidenceOut)
def delete_evidence_item(
    evidence_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> RentalEvidenceOut:
    """Delete submitter's own evidence ONLY prior to checkpoint lock."""
    return RentalEvidenceOut.model_validate(
        delete_evidence_before_lock(
            db,
            evidence_id=evidence_id,
            actor_id=auth_ctx.user.id,
            storage=storage,
        )
    )


@evidence_router.post(
    "/rentals/{rental_id}/checkpoints/{stage}/confirm",
    response_model=RentalEvidenceCheckpointOut,
)
def post_confirm_evidence_checkpoint(
    rental_id: UUID,
    stage: ConditionStage,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> RentalEvidenceCheckpointOut:
    """Confirm participant's condition evidence submission (does not alter Rental state)."""
    return RentalEvidenceCheckpointOut.model_validate(
        confirm_evidence_checkpoint(
            db,
            rental_id=rental_id,
            stage=stage,
            actor_id=auth_ctx.user.id,
        )
    )


@evidence_router.post(
    "/rentals/{rental_id}/checkpoints/{stage}/exception",
    response_model=RentalEvidenceCheckpointOut,
)
def post_checkpoint_exception(
    rental_id: UUID,
    stage: ConditionStage,
    payload: EvidenceCheckpointExceptionRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> RentalEvidenceCheckpointOut:
    """Explicitly record missing/refused/failed condition evidence with audit trail."""
    return RentalEvidenceCheckpointOut.model_validate(
        record_missing_evidence_exception(
            db,
            rental_id=rental_id,
            stage=stage,
            actor_id=auth_ctx.user.id,
            reason=payload.reason,
            notes=payload.notes,
        )
    )


# ---------------------------------------------------------------------------
# Post-Rental Reviews & Reporting
# ---------------------------------------------------------------------------


@reviews_router.post(
    "/rentals/{rental_id}",
    response_model=RentalReviewOut,
    status_code=status.HTTP_201_CREATED,
)
def post_rental_review(
    rental_id: UUID,
    payload: RentalReviewCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> RentalReviewOut:
    """Submit post-rental review after rental reaches RETURNED."""
    return RentalReviewOut.model_validate(
        create_rental_review(
            db,
            rental_id=rental_id,
            reviewer_id=auth_ctx.user.id,
            payload=payload,
        )
    )


@reviews_router.get("/rentals/{rental_id}", response_model=list[RentalReviewOut])
def get_rental_reviews(
    rental_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_EVIDENCE_PARTICIPANT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalReviewOut]:
    """List reviews for a specific rental (participant or Admin)."""
    return [
        RentalReviewOut.model_validate(r)
        for r in list_reviews_for_rental(
            db,
            rental_id=rental_id,
            viewer_id=auth_ctx.user.id,
            is_admin=UserRole.ADMIN in auth_ctx.roles,
        )
    ]


@reviews_router.get("/items/{item_id}", response_model=list[RentalReviewOut])
def get_public_item_reviews(
    item_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> list[RentalReviewOut]:
    """List published reviews for a rental item without private dispute details."""
    return [
        RentalReviewOut.model_validate(r)
        for r in list_public_reviews_for_item(db, item_id=item_id)
    ]


@reviews_router.get("/users/{user_id}", response_model=list[RentalReviewOut])
def get_public_user_reviews(
    user_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    subject_role: str | None = Query(default=None),
) -> list[RentalReviewOut]:
    """List published reviews received by a user without exposing private dispute details."""
    return [
        RentalReviewOut.model_validate(r)
        for r in list_public_reviews_for_user(db, user_id=user_id, subject_role=subject_role)
    ]


@reviews_router.post(
    "/{review_id}/report",
    response_model=ReviewReportOut,
    status_code=status.HTTP_201_CREATED,
)
def post_report_review(
    review_id: UUID,
    payload: ReviewReportCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> ReviewReportOut:
    """Report an inappropriate review for Admin moderation."""
    return ReviewReportOut.model_validate(
        report_review(
            db,
            review_id=review_id,
            reporter_id=auth_ctx.user.id,
            payload=payload,
        )
    )


# ---------------------------------------------------------------------------
# Structured Disputes (Owner / Renter)
# ---------------------------------------------------------------------------


@disputes_router.post("", response_model=DisputeOut, status_code=status.HTTP_201_CREATED)
def post_create_dispute(
    payload: DisputeCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DisputeOut:
    """Open a structured dispute linked to Rental ID and optional evidence."""
    return DisputeOut.model_validate(
        create_dispute(
            db,
            actor_id=auth_ctx.user.id,
            payload=payload,
            settings=settings,
        )
    )


@disputes_router.get("", response_model=list[DisputeOut])
def get_my_disputes(
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    rental_id: Annotated[UUID | None, Query()] = None,
) -> list[DisputeOut]:
    """List disputes where caller is Owner or Renter (internal admin notes excluded)."""
    return [
        DisputeOut.model_validate(d)
        for d in list_disputes_for_user(
            db,
            user_id=auth_ctx.user.id,
            rental_id=rental_id,
        )
    ]


@disputes_router.get("/{dispute_id}", response_model=DisputeOut)
def get_dispute(
    dispute_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> DisputeOut:
    """Retrieve participant dispute view (never exposes internal admin notes)."""
    return DisputeOut.model_validate(
        get_dispute_detail(
            db,
            dispute_id=dispute_id,
            viewer_id=auth_ctx.user.id,
            is_admin=False,
        )
    )


@disputes_router.post("/{dispute_id}/messages", response_model=DisputeOut)
def post_dispute_message(
    dispute_id: UUID,
    payload: DisputeMessageCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> DisputeOut:
    """Append participant message to dispute thread."""
    return DisputeOut.model_validate(
        add_dispute_message(
            db,
            dispute_id=dispute_id,
            actor_id=auth_ctx.user.id,
            is_admin=False,
            payload=payload,
        )
    )


@disputes_router.post("/{dispute_id}/evidence", response_model=DisputeOut)
def post_attach_dispute_evidence(
    dispute_id: UUID,
    payload: DisputeAttachEvidenceRequest,
    auth_ctx: Annotated[AuthContext, Depends(_MARKETPLACE_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> DisputeOut:
    """Attach PRE_HANDOVER, POST_RETURN, or append-only dispute evidence."""
    return DisputeOut.model_validate(
        attach_dispute_evidence(
            db,
            dispute_id=dispute_id,
            actor_id=auth_ctx.user.id,
            is_admin=False,
            payload=payload,
        )
    )
