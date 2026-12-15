from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import UserRole
from app.database import get_db
from app.modules.handovers.service import (
    generate_handover_code,
    list_handovers_for_job,
    list_handovers_for_rental,
    verify_handover_code,
)
from app.schemas import (
    HandoverCodeGenerateOut,
    HandoverCodeGenerateRequest,
    HandoverCodeVerifyRequest,
    HandoverVerificationOut,
    HandoverVerifyOut,
)

router = APIRouter(prefix="/handovers", tags=["handovers"])

_HANDOVER_PARTICIPANT_ROLES = require_roles(
    UserRole.OWNER,
    UserRole.RENTER,
    UserRole.DELIVERY_PARTNER,
)
_VIEW_ROLES = require_roles(
    UserRole.OWNER,
    UserRole.RENTER,
    UserRole.DELIVERY_PARTNER,
    UserRole.ADMIN,
)


@router.post("/generate", response_model=HandoverCodeGenerateOut)
def post_generate_handover_code(
    payload: HandoverCodeGenerateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_HANDOVER_PARTICIPANT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HandoverCodeGenerateOut:
    """Designated Code Recipient generates a fresh 6-digit In-App Handover Code."""
    return generate_handover_code(
        db,
        actor_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )


@router.post("/verify", response_model=HandoverVerifyOut)
def post_verify_handover_code(
    payload: HandoverCodeVerifyRequest,
    auth_ctx: Annotated[AuthContext, Depends(_HANDOVER_PARTICIPANT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HandoverVerifyOut:
    """Designated Giver verifies the 6-digit In-App Handover Code."""
    return verify_handover_code(
        db,
        actor_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )


@router.get("/rentals/{rental_id}", response_model=list[HandoverVerificationOut])
def get_rental_handovers(
    rental_id: UUID,
    auth_ctx: Annotated[
        AuthContext,
        Depends(require_roles(UserRole.OWNER, UserRole.RENTER, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[HandoverVerificationOut]:
    """Retrieve non-secret handover verification metadata for a rental."""
    return list_handovers_for_rental(
        db,
        rental_id=rental_id,
        viewer_user_id=auth_ctx.user.id,
        is_admin=UserRole.ADMIN in auth_ctx.roles,
    )


@router.get("/jobs/{job_id}", response_model=list[HandoverVerificationOut])
def get_job_handovers(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_VIEW_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> list[HandoverVerificationOut]:
    """Retrieve non-secret handover verification metadata for a delivery job."""
    return list_handovers_for_job(
        db,
        job_id=job_id,
        viewer_user_id=auth_ctx.user.id,
        is_admin=UserRole.ADMIN in auth_ctx.roles,
    )
