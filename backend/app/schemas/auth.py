from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.core.enums import AuthOtpPurpose, DeliveryApprovalStatus, UserRole


class UserProfileOut(BaseModel):
    """Public/authenticated user profile fields."""

    full_name: str
    display_name: str | None = None
    bio: str | None = None
    city: str | None = None
    neighborhood: str | None = None
    avatar_url: str | None = None
    avatar_thumb_url: str | None = None
    preferred_city: str | None = None
    preferred_lat: float | None = None
    preferred_lng: float | None = None
    show_neighborhood_publicly: bool = True
    allow_public_reviews: bool = True


class UserProfileUpdateRequest(BaseModel):
    """Profile update payload for current authenticated user."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    display_name: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    city: str | None = Field(default=None, max_length=100)
    neighborhood: str | None = Field(default=None, max_length=100)
    avatar_url: str | None = Field(default=None, max_length=500)
    avatar_thumb_url: str | None = Field(default=None, max_length=500)
    preferred_city: str | None = Field(default=None, max_length=100)
    preferred_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    preferred_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    show_neighborhood_publicly: bool | None = None
    allow_public_reviews: bool | None = None
    phone: str | None = Field(default=None, max_length=32)


class DeliveryPartnerProfileOut(BaseModel):
    """Delivery partner onboarding & operational profile."""

    vehicle_type: str
    vehicle_details: str | None = None
    service_area: str
    license_number: str | None = None
    verification_doc_ref: str | None = None
    contact_phone: str | None = None
    is_available: bool = True
    approval_status: DeliveryApprovalStatus
    rejection_reason: str | None = None


class DeliveryPartnerProfileUpdateRequest(BaseModel):
    """Update delivery partner vehicle, service area, and availability."""

    vehicle_type: str | None = Field(default=None, min_length=2, max_length=50)
    vehicle_details: str | None = Field(default=None, max_length=255)
    service_area: str | None = Field(default=None, min_length=2, max_length=150)
    license_number: str | None = Field(default=None, max_length=100)
    verification_doc_ref: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=32)
    is_available: bool | None = None


class SwitchRoleRequest(BaseModel):
    """Switch active workspace role for a unified user account."""

    target_role: UserRole


class UserSummaryOut(BaseModel):
    """Authenticated user identity, roles, and profile."""

    id: UUID
    email: EmailStr
    phone: str | None = None
    active_role: UserRole
    roles: list[UserRole]
    is_verified: bool
    email_verified: bool = False
    phone_verified: bool = False
    is_active: bool
    suspended_at: datetime | None = None
    created_at: datetime
    profile: UserProfileOut
    delivery_partner_profile: DeliveryPartnerProfileOut | None = None


class RegisterRequest(BaseModel):
    """Public account registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=32)
    city: str | None = Field(default=None, max_length=100)
    account_type: Literal["STANDARD", "DELIVERY_PARTNER", "ADMIN"] = "STANDARD"
    vehicle_type: str | None = Field(default=None, max_length=50)
    vehicle_details: str | None = Field(default=None, max_length=255)
    service_area: str | None = Field(default=None, max_length=150)
    license_number: str | None = Field(default=None, max_length=100)
    verification_doc_ref: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    """Email + password authentication request."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(min_length=16)


class LogoutRequest(BaseModel):
    """Logout payload supporting single-session or all-session revocation."""

    all_sessions: bool = False


class PasswordResetRequest(BaseModel):
    """Initiate password reset flow."""

    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    """Complete password reset using issued token."""

    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetAckResponse(BaseModel):
    """Safe password reset acknowledgement."""

    message: str


class TokenPair(BaseModel):
    """JWT access token and opaque refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    session_id: UUID


class AuthResponse(BaseModel):
    """Authentication response returning tokens and current user state."""

    tokens: TokenPair
    user: UserSummaryOut


class AuthOtpRequest(BaseModel):
    """Request an authentication OTP strictly for registration or login verification."""

    email: EmailStr
    purpose: AuthOtpPurpose


class AuthOtpAckResponse(BaseModel):
    """Safe acknowledgement after requesting a registration/login OTP."""

    message: str
    purpose: AuthOtpPurpose
    expires_at: datetime
    dev_otp: str | None = None


class AuthOtpVerifyRequest(BaseModel):
    """Verify registration or login OTP."""

    email: EmailStr
    purpose: AuthOtpPurpose
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class AuthOtpVerifyOut(BaseModel):
    """Result of verifying registration or login OTP."""

    verified: bool
    purpose: AuthOtpPurpose
    user: UserSummaryOut
    tokens: TokenPair | None = None


class ChangePasswordRequest(BaseModel):
    """Authenticated password update payload."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AuthSessionOut(BaseModel):
    """Sanitized active session entry (never exposes token hashes or raw full IP)."""

    id: UUID
    active_role: UserRole
    user_agent: str | None = None
    masked_ip: str | None = None
    is_current: bool
    created_at: datetime
    last_used_at: datetime | None = None
    rotated_at: datetime | None = None
    expires_at: datetime
    revoked_at: datetime | None = None
    revoked_reason: str | None = None


class SessionRevokeAckResponse(BaseModel):
    """Result of revoking other active sessions."""

    revoked_count: int
    message: str
