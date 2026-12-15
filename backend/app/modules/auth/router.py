from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, get_current_auth_context
from app.database import get_db
from app.modules.auth.service import (
    confirm_password_reset,
    create_password_reset_token,
    login_user,
    logout_session,
    refresh_session,
    register_user,
    request_auth_otp,
    verify_auth_otp,
)
from app.schemas import (
    AuthOtpAckResponse,
    AuthOtpRequest,
    AuthOtpVerifyOut,
    AuthOtpVerifyRequest,
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    PasswordResetAckResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def post_register(
    payload: RegisterRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthResponse:
    """Register a unified Owner+Renter user or Delivery Partner applicant."""
    return register_user(
        db,
        payload=payload,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )


@router.post("/login", response_model=AuthResponse)
def post_login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthResponse:
    """Authenticate with email and password."""
    return login_user(
        db,
        payload=payload,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )


@router.post("/otp/request", response_model=AuthOtpAckResponse)
def post_auth_otp_request(
    payload: AuthOtpRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthOtpAckResponse:
    """Issue a verification OTP strictly for user registration or login."""
    return request_auth_otp(db, payload=payload, settings=settings)


@router.post("/otp/verify", response_model=AuthOtpVerifyOut)
def post_auth_otp_verify(
    payload: AuthOtpVerifyRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthOtpVerifyOut:
    """Verify registration or login OTP."""
    return verify_auth_otp(
        db,
        payload=payload,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )


@router.post("/refresh", response_model=AuthResponse)
def post_refresh(
    payload: RefreshRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthResponse:
    """Rotate refresh token and issue a fresh access token."""
    return refresh_session(db, payload=payload, settings=settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def post_logout(
    auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    payload: LogoutRequest | None = None,
) -> Response:
    """Revoke current session (or all active sessions)."""
    logout_session(
        db,
        auth_ctx=auth_ctx,
        all_sessions=payload.all_sessions if payload else False,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password-reset/request", response_model=PasswordResetAckResponse)
def post_password_reset_request(
    payload: PasswordResetRequest,
    db: Annotated[Session, Depends(get_db)],
) -> PasswordResetAckResponse:
    """Initiate password reset flow without leaking account existence."""
    create_password_reset_token(db, payload=payload)
    return PasswordResetAckResponse(
        message="If an active account matches that email, a reset link has been prepared."
    )


@router.post("/password-reset/confirm", response_model=PasswordResetAckResponse)
def post_password_reset_confirm(
    payload: PasswordResetConfirmRequest,
    db: Annotated[Session, Depends(get_db)],
) -> PasswordResetAckResponse:
    """Confirm password reset using a valid, unexpired token."""
    confirm_password_reset(db, payload=payload)
    return PasswordResetAckResponse(message="Password has been updated.")
