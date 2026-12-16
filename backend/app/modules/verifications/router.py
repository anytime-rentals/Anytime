from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, get_current_auth_context
from app.database import get_db
from app.modules.evidence_disputes import get_storage_dep
from app.modules.verifications.service import (
    confirm_contact_verification,
    list_my_verifications,
    presign_identity_document,
    request_contact_verification,
    submit_identity_verification,
)
from app.schemas import (
    ContactVerifyAckOut,
    ContactVerifyConfirmRequest,
    ContactVerifyRequest,
    UserVerificationOut,
    VerificationPresignOut,
    VerificationPresignRequest,
    VerificationSubmitRequest,
)
from app.services.storage import StorageProviderProtocol

router = APIRouter(prefix="/verifications", tags=["verifications"])


@router.get("/me", response_model=list[UserVerificationOut])
def get_my_verifications(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> list[UserVerificationOut]:
    """List current user's verification records and review statuses."""
    return list_my_verifications(db, auth_ctx=auth_ctx)


@router.post("/contact/request", response_model=ContactVerifyAckOut)
def post_request_contact_verification(
    payload: ContactVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ContactVerifyAckOut:
    """Initiate email or phone verification."""
    return request_contact_verification(
        db,
        auth_ctx=auth_ctx,
        scope=payload.scope,
        settings=settings,
    )


@router.post("/contact/confirm", response_model=UserVerificationOut)
def post_confirm_contact_verification(
    payload: ContactVerifyConfirmRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserVerificationOut:
    """Confirm email or phone verification code."""
    return confirm_contact_verification(
        db,
        auth_ctx=auth_ctx,
        scope=payload.scope,
        code=payload.code,
        settings=settings,
    )


@router.post(
    "/identity/presign",
    response_model=VerificationPresignOut,
    status_code=status.HTTP_201_CREATED,
)
def post_presign_identity_document(
    payload: VerificationPresignRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> VerificationPresignOut:
    """Issue private short-lived MinIO upload URL for identity verification document."""
    return presign_identity_document(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        settings=settings,
        storage=storage,
    )


@router.post("/identity/submit", response_model=UserVerificationOut)
def post_submit_identity_verification(
    payload: VerificationSubmitRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> UserVerificationOut:
    """Verify uploaded KYC document signature and submit for Trust & Safety review."""
    return submit_identity_verification(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        storage=storage,
        settings=settings,
    )
