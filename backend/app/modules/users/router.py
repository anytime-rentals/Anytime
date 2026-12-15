from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, get_current_auth_context, require_roles
from app.core.enums import UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.modules.users.service import (
    serialize_user_summary,
    switch_active_role,
    update_current_user_profile,
    update_delivery_partner_profile,
)
from app.schemas import (
    DeliveryPartnerProfileOut,
    DeliveryPartnerProfileUpdateRequest,
    SwitchRoleRequest,
    TokenPair,
    UserProfileUpdateRequest,
    UserSummaryOut,
)

router = APIRouter(prefix="/users", tags=["users"])


class SwitchRoleResponse(BaseModel):
    """Updated user summary and fresh access token reflecting active_role."""

    user: UserSummaryOut
    tokens: TokenPair


@router.get("/me", response_model=UserSummaryOut)
def get_me(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
) -> UserSummaryOut:
    """Return current authenticated user profile and granted roles."""
    return serialize_user_summary(auth_ctx.user)


@router.patch("/me", response_model=UserSummaryOut)
def patch_me(
    payload: UserProfileUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserSummaryOut:
    """Update current authenticated user profile."""
    return update_current_user_profile(db, auth_ctx, payload)


@router.post("/me/switch-role", response_model=SwitchRoleResponse)
def post_switch_role(
    payload: SwitchRoleRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SwitchRoleResponse:
    """Switch active role (e.g. OWNER <-> RENTER) on the unified account."""
    user_summary, tokens = switch_active_role(
        db,
        auth_ctx,
        target_role=payload.target_role,
        settings=settings,
    )
    return SwitchRoleResponse(user=user_summary, tokens=tokens)


@router.get("/me/delivery-profile", response_model=DeliveryPartnerProfileOut)
def get_delivery_profile(
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
) -> DeliveryPartnerProfileOut:
    """Retrieve delivery partner profile (requires DELIVERY_PARTNER role)."""
    summary = serialize_user_summary(auth_ctx.user)
    if summary.delivery_partner_profile is None:
        raise AnytimeError(
            code="PARTNER_PROFILE_NOT_FOUND",
            message="Delivery partner profile does not exist for this account.",
            status_code=404,
        )
    return summary.delivery_partner_profile


@router.patch("/me/delivery-profile", response_model=DeliveryPartnerProfileOut)
def patch_delivery_profile(
    payload: DeliveryPartnerProfileUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryPartnerProfileOut:
    """Update delivery partner vehicle/service area details."""
    return update_delivery_partner_profile(db, auth_ctx, payload)
