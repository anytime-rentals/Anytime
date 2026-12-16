from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, get_current_auth_context, require_roles
from app.core.enums import UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.modules.evidence_disputes import get_storage_dep
from app.modules.users.profile_service import (
    create_personal_data_export,
    get_or_create_preferences,
    get_profile_dashboard,
    get_public_profile,
    list_personal_data_exports,
    request_account_deletion,
    update_preferences,
    upload_user_avatar,
)
from app.modules.users.service import (
    serialize_user_summary,
    switch_active_role,
    update_current_user_profile,
    update_delivery_partner_profile,
)
from app.schemas import (
    AccountDeletionOut,
    AccountDeletionRequest,
    AvatarUploadOut,
    DataExportOut,
    DeliveryPartnerProfileOut,
    DeliveryPartnerProfileUpdateRequest,
    ProfileDashboardOut,
    PublicProfileOut,
    SwitchRoleRequest,
    TokenPair,
    UserPreferencesOut,
    UserPreferencesUpdateRequest,
    UserProfileUpdateRequest,
    UserSummaryOut,
)
from app.services.storage import StorageProviderProtocol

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


@router.get("/me/dashboard", response_model=ProfileDashboardOut)
def get_me_dashboard(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> ProfileDashboardOut:
    """Return Owner/Renter reputation, verification status, and membership overview."""
    return get_profile_dashboard(db, auth_ctx=auth_ctx)


@router.post("/me/avatar", response_model=AvatarUploadOut, status_code=status.HTTP_201_CREATED)
async def post_upload_avatar(
    request: Request,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> AvatarUploadOut:
    """Validate and upload profile avatar + thumbnail into private storage."""
    body = await request.body()
    content_type = request.headers.get("content-type", "image/jpeg")
    return upload_user_avatar(
        db,
        auth_ctx=auth_ctx,
        content=body,
        content_type=content_type,
        storage=storage,
        api_v1_prefix=settings.api_v1_prefix,
    )


@router.get("/avatar-content/{object_key:path}")
def get_avatar_content(
    object_key: str,
    storage: Annotated[StorageProviderProtocol, Depends(get_storage_dep)],
) -> Response:
    """Serve strictly allow-listed user avatar files from private MinIO/S3 storage."""
    normalized = object_key.lstrip("/")
    if not normalized.startswith("avatars/") or ".." in normalized:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only avatar images can be served from this endpoint.",
            status_code=403,
        )
    fetched = storage.get_object_bytes(object_key=normalized)
    if fetched is None:
        raise AnytimeError(
            code="MEDIA_NOT_FOUND",
            message="Avatar image not found.",
            status_code=404,
        )
    content, content_type = fetched
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=1800",
            "Cross-Origin-Resource-Policy": "cross-origin",
        },
    )


@router.get("/me/preferences", response_model=UserPreferencesOut)
def get_my_preferences(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserPreferencesOut:
    """Retrieve notification and privacy preferences."""
    return get_or_create_preferences(db, user_id=auth_ctx.user.id)


@router.patch("/me/preferences", response_model=UserPreferencesOut)
def patch_my_preferences(
    payload: UserPreferencesUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserPreferencesOut:
    """Update notification and privacy preferences."""
    return update_preferences(db, auth_ctx=auth_ctx, payload=payload)


@router.post("/me/data-export", response_model=DataExportOut, status_code=status.HTTP_201_CREATED)
def post_request_data_export(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> DataExportOut:
    """Generate sanitized personal data export bundle."""
    return create_personal_data_export(db, auth_ctx=auth_ctx)


@router.get("/me/data-exports", response_model=list[DataExportOut])
def get_my_data_exports(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DataExportOut]:
    """List previously requested personal data exports."""
    return list_personal_data_exports(db, auth_ctx=auth_ctx)


@router.post("/me/deletion-request", response_model=AccountDeletionOut)
def post_request_account_deletion(
    payload: AccountDeletionRequest,
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> AccountDeletionOut:
    """Submit audited account deletion request."""
    return request_account_deletion(db, auth_ctx=auth_ctx, payload=payload)


@router.get("/{user_id}/public-profile", response_model=PublicProfileOut)
def get_user_public_profile(
    user_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> PublicProfileOut:
    """Public profile endpoint returning strictly allow-listed reputation & bio fields."""
    return get_public_profile(db, user_id=user_id)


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
