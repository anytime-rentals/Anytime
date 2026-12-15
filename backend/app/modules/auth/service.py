import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import AuthOtpPurpose, DeliveryApprovalStatus, UserRole
from app.core.exceptions import AnytimeError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import (
    AuthOtp,
    AuthSession,
    DeliveryPartnerProfile,
    PasswordResetToken,
    User,
    UserProfile,
    UserRoleAssignment,
)
from app.modules.memberships.service import assign_default_memberships
from app.modules.rentals.security_utils import (
    generate_six_digit_code,
    hash_verification_code,
    verify_code_hash,
)
from app.modules.users.service import serialize_user_summary
from app.schemas import (
    AuthOtpAckResponse,
    AuthOtpRequest,
    AuthOtpVerifyOut,
    AuthOtpVerifyRequest,
    AuthResponse,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)


def _issue_session_tokens(
    db: Session,
    *,
    user: User,
    roles: list[UserRole],
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> TokenPair:
    """Create a persistent AuthSession and return signed access + refresh tokens."""
    now = datetime.now(UTC)
    raw_refresh = generate_opaque_token()
    session_expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        active_role=user.active_role,
        expires_at=session_expires_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(session)
    db.flush()

    access_token, access_expires_at = create_access_token(
        user_id=user.id,
        session_id=session.id,
        active_role=user.active_role,
        roles=[r.value for r in roles],
        settings=settings,
    )
    return TokenPair(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_at=access_expires_at,
        session_id=session.id,
    )


def register_user(
    db: Session,
    *,
    payload: RegisterRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Register a unified Owner+Renter account or a Delivery Partner applicant."""
    if payload.account_type == "ADMIN":
        raise AnytimeError(
            code="FORBIDDEN",
            message="Admin permissions cannot be granted through public registration.",
            status_code=403,
        )

    normalized_email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)) is not None:
        raise AnytimeError(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email address already exists.",
            status_code=409,
        )

    if payload.phone:
        if db.scalar(select(User).where(User.phone == payload.phone)) is not None:
            raise AnytimeError(
                code="PHONE_ALREADY_EXISTS",
                message="An account with this phone number already exists.",
                status_code=409,
            )

    if payload.account_type == "DELIVERY_PARTNER":
        if not payload.vehicle_type or not payload.service_area:
            raise AnytimeError(
                code="VALIDATION_ERROR",
                message="Delivery partner registration requires vehicle_type and service_area.",
                status_code=422,
            )
        granted_roles = [UserRole.DELIVERY_PARTNER]
        initial_active_role = UserRole.DELIVERY_PARTNER
    else:
        # Unified single account supports both Owner and Renter capabilities.
        granted_roles = [UserRole.RENTER, UserRole.OWNER]
        initial_active_role = UserRole.RENTER

    user = User(
        email=normalized_email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        active_role=initial_active_role.value,
        is_verified=False,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        city=payload.city,
    )
    db.add(profile)

    for role in granted_roles:
        db.add(
            UserRoleAssignment(
                user_id=user.id,
                role=role.value,
                is_active=True,
            )
        )

    if payload.account_type == "DELIVERY_PARTNER":
        db.add(
            DeliveryPartnerProfile(
                user_id=user.id,
                vehicle_type=payload.vehicle_type.strip(),
                vehicle_details=(
                    payload.vehicle_details.strip() if payload.vehicle_details else None
                ),
                service_area=payload.service_area.strip(),
                license_number=payload.license_number,
                verification_doc_ref=payload.verification_doc_ref,
                contact_phone=payload.contact_phone or payload.phone,
                is_available=True,
                approval_status=DeliveryApprovalStatus.PENDING.value,
            )
        )

    assign_default_memberships(db, user.id, granted_roles)
    tokens = _issue_session_tokens(
        db,
        user=user,
        roles=granted_roles,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.commit()

    loaded_user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.id == user.id)
    )
    assert loaded_user is not None
    return AuthResponse(tokens=tokens, user=serialize_user_summary(loaded_user))


def login_user(
    db: Session,
    *,
    payload: LoginRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Verify email/password and establish an authenticated session."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.email == normalized_email)
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AnytimeError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=401,
        )
    if not user.is_active:
        raise AnytimeError(
            code="USER_INACTIVE",
            message="This account has been deactivated.",
            status_code=403,
        )

    roles = [UserRole(r.role) for r in user.role_assignments if r.is_active]
    if not roles:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Account has no active roles.",
            status_code=403,
        )

    tokens = _issue_session_tokens(
        db,
        user=user,
        roles=roles,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.commit()
    return AuthResponse(tokens=tokens, user=serialize_user_summary(user))


def refresh_session(
    db: Session,
    *,
    payload: RefreshRequest,
    settings: Settings,
) -> AuthResponse:
    """Rotate refresh token and issue a fresh access token."""
    token_digest = hash_token(payload.refresh_token)
    session = db.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_digest)
    )
    if session is None:
        raise AnytimeError(
            code="INVALID_REFRESH_TOKEN",
            message="Refresh token is invalid.",
            status_code=401,
        )
    if session.revoked_at is not None:
        raise AnytimeError(
            code="SESSION_REVOKED",
            message="Session has been revoked.",
            status_code=401,
        )
    if ensure_utc(session.expires_at) <= datetime.now(UTC):
        raise AnytimeError(
            code="SESSION_EXPIRED",
            message="Session has expired.",
            status_code=401,
        )

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.id == session.user_id)
    )
    if user is None or not user.is_active:
        raise AnytimeError(
            code="USER_INACTIVE",
            message="User account is inactive.",
            status_code=401,
        )

    roles = [UserRole(r.role) for r in user.role_assignments if r.is_active]
    new_raw_refresh = generate_opaque_token()
    session.refresh_token_hash = hash_token(new_raw_refresh)
    session.active_role = user.active_role

    access_token, expires_at = create_access_token(
        user_id=user.id,
        session_id=session.id,
        active_role=user.active_role,
        roles=[r.value for r in roles],
        settings=settings,
    )
    db.commit()
    return AuthResponse(
        tokens=TokenPair(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            expires_at=expires_at,
            session_id=session.id,
        ),
        user=serialize_user_summary(user),
    )


def logout_session(
    db: Session,
    *,
    auth_ctx: AuthContext,
    all_sessions: bool = False,
) -> None:
    """Revoke current session or all active sessions for the user."""
    now = datetime.now(UTC)
    if all_sessions:
        sessions = list(
            db.scalars(
                select(AuthSession).where(
                    AuthSession.user_id == auth_ctx.user.id,
                    AuthSession.revoked_at.is_(None),
                )
            ).all()
        )
        for sess in sessions:
            sess.revoked_at = now
    else:
        auth_ctx.session.revoked_at = now
    db.commit()


def create_password_reset_token(
    db: Session,
    *,
    payload: PasswordResetRequest,
) -> str | None:
    """Create a password reset token record if the email exists; return raw token for dispatch."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email, User.is_active.is_(True)))
    if user is None:
        return None

    raw_token = generate_opaque_token()
    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    db.add(reset_record)
    db.commit()
    return raw_token


def confirm_password_reset(
    db: Session,
    *,
    payload: PasswordResetConfirmRequest,
) -> None:
    """Validate reset token, update password hash, and revoke existing sessions."""
    now = datetime.now(UTC)
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_token(payload.token)
        )
    )
    if record is None or record.used_at is not None:
        raise AnytimeError(
            code="INVALID_RESET_TOKEN",
            message="Password reset token is invalid or already used.",
            status_code=400,
        )
    if ensure_utc(record.expires_at) <= now:
        raise AnytimeError(
            code="RESET_TOKEN_EXPIRED",
            message="Password reset token has expired.",
            status_code=400,
        )

    user = db.scalar(select(User).where(User.id == record.user_id))
    if user is None or not user.is_active:
        raise AnytimeError(
            code="USER_INACTIVE",
            message="User account is unavailable.",
            status_code=400,
        )

    user.password_hash = hash_password(payload.new_password)
    record.used_at = now

    active_sessions = list(
        db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
    )
    for sess in active_sessions:
        sess.revoked_at = now

    db.commit()


def request_auth_otp(
    db: Session,
    *,
    payload: AuthOtpRequest,
    settings: Settings,
) -> AuthOtpAckResponse:
    """Issue a hashed OTP strictly for registration or login verification."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email, User.is_active.is_(True)))
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=settings.otp_expiry_seconds)

    if user is None:
        return AuthOtpAckResponse(
            message="If the account is eligible, a verification OTP has been prepared.",
            purpose=payload.purpose,
            expires_at=expires_at,
            dev_otp=None,
        )

    latest = db.scalar(
        select(AuthOtp)
        .where(
            AuthOtp.user_id == user.id,
            AuthOtp.purpose == payload.purpose.value,
            AuthOtp.verified_at.is_(None),
            AuthOtp.invalidated_at.is_(None),
        )
        .order_by(AuthOtp.created_at.desc())
    )
    if latest is not None:
        cooldown_until = ensure_utc(latest.created_at) + timedelta(
            seconds=settings.otp_resend_cooldown_seconds
        )
        if cooldown_until > now and latest.attempt_count == 0:
            raise AnytimeError(
                code="AUTH_OTP_COOLDOWN",
                message="Please wait before requesting another verification OTP.",
                status_code=429,
            )
        latest.invalidated_at = now

    raw_otp = generate_six_digit_code(settings.otp_length)
    salt = secrets.token_hex(16)
    db.add(
        AuthOtp(
            user_id=user.id,
            purpose=payload.purpose.value,
            otp_hash=hash_verification_code(
                scope_id=user.id,
                purpose=f"AUTH:{payload.purpose.value}",
                salt=salt,
                code=raw_otp,
                secret_key=settings.jwt_secret_key,
            ),
            otp_salt=salt,
            expires_at=expires_at,
            max_attempts=settings.otp_max_attempts,
            created_at=now,
            updated_at=now,
        )
    )
    db.commit()

    dev_otp = (
        raw_otp
        if settings.app_env in ("development", "test") and settings.expose_dev_otp
        else None
    )
    return AuthOtpAckResponse(
        message="Verification OTP generated for account authentication.",
        purpose=payload.purpose,
        expires_at=expires_at,
        dev_otp=dev_otp,
    )


def verify_auth_otp(
    db: Session,
    *,
    payload: AuthOtpVerifyRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthOtpVerifyOut:
    """Verify registration or login OTP independently of rental/delivery handovers."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.email == normalized_email, User.is_active.is_(True))
    )
    if user is None:
        raise AnytimeError(
            code="INVALID_AUTH_OTP",
            message="Invalid or expired verification OTP.",
            status_code=400,
        )

    otp_row = db.scalar(
        select(AuthOtp)
        .where(
            AuthOtp.user_id == user.id,
            AuthOtp.purpose == payload.purpose.value,
            AuthOtp.invalidated_at.is_(None),
        )
        .order_by(AuthOtp.created_at.desc())
        .with_for_update()
    )
    now = datetime.now(UTC)
    if otp_row is None or otp_row.verified_at is not None:
        raise AnytimeError(
            code="INVALID_AUTH_OTP",
            message="No active verification OTP found for this account.",
            status_code=400,
        )
    if ensure_utc(otp_row.expires_at) <= now:
        otp_row.invalidated_at = now
        db.commit()
        raise AnytimeError(
            code="AUTH_OTP_EXPIRED",
            message="Verification OTP has expired.",
            status_code=400,
        )
    if otp_row.attempt_count >= otp_row.max_attempts:
        raise AnytimeError(
            code="AUTH_OTP_ATTEMPTS_EXCEEDED",
            message="Maximum OTP attempts exceeded.",
            status_code=429,
        )

    is_valid = verify_code_hash(
        scope_id=user.id,
        purpose=f"AUTH:{payload.purpose.value}",
        salt=otp_row.otp_salt,
        candidate_code=payload.otp,
        expected_hash=otp_row.otp_hash,
        secret_key=settings.jwt_secret_key,
    )
    if not is_valid:
        otp_row.attempt_count += 1
        otp_row.last_attempt_at = now
        if otp_row.attempt_count >= otp_row.max_attempts:
            otp_row.invalidated_at = now
        db.commit()
        raise AnytimeError(
            code="INVALID_AUTH_OTP",
            message="Incorrect verification OTP.",
            status_code=400,
            details={"attempts_remaining": max(0, otp_row.max_attempts - otp_row.attempt_count)},
        )

    otp_row.verified_at = now
    otp_row.invalidated_at = now
    tokens: TokenPair | None = None
    if payload.purpose == AuthOtpPurpose.REGISTRATION_VERIFICATION:
        user.is_verified = True
    elif payload.purpose == AuthOtpPurpose.LOGIN_VERIFICATION:
        roles = [UserRole(r.role) for r in user.role_assignments if r.is_active]
        tokens = _issue_session_tokens(
            db,
            user=user,
            roles=roles,
            settings=settings,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    db.commit()
    db.refresh(user)
    return AuthOtpVerifyOut(
        verified=True,
        purpose=payload.purpose,
        user=serialize_user_summary(user),
        tokens=tokens,
    )
