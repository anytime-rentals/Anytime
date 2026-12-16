import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.core.deps import AuthContext, ensure_utc
from app.core.enums import (
    AuthOtpPurpose,
    DeliveryApprovalStatus,
    SecurityEventSeverity,
    UserRole,
)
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
from app.modules.auth.security_service import (
    enforce_rate_limit,
    mask_ip_address,
    record_security_event,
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
    AuthSessionOut,
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    SessionRevokeAckResponse,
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
        last_used_at=now,
        user_agent=user_agent[:255] if user_agent else None,
        ip_address=ip_address[:64] if ip_address else None,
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
    """Register a unified Owner+Renter user or a Delivery Partner applicant."""
    enforce_rate_limit(
        scope="auth_register",
        identifier=ip_address or "unknown",
        limit=settings.auth_rate_limit_per_minute,
        window_seconds=60,
        settings=settings,
        db=db,
        ip_address=ip_address,
    )
    if payload.account_type == "ADMIN":
        record_security_event(
            db,
            event_type="ADMIN_REGISTRATION_BLOCKED",
            severity=SecurityEventSeverity.WARN,
            ip_address=ip_address,
            user_agent=user_agent,
            commit=True,
        )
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
    """Verify email/password with brute-force lockout protection and rate limiting."""
    normalized_email = payload.email.strip().lower()
    enforce_rate_limit(
        scope="auth_login_ip",
        identifier=ip_address or "unknown",
        limit=max(
            settings.login_rate_limit_per_minute * 2,
            settings.auth_rate_limit_per_minute * 2,
        ),
        window_seconds=60,
        settings=settings,
        db=db,
        ip_address=ip_address,
    )
    enforce_rate_limit(
        scope="auth_login",
        identifier=f"{ip_address or 'unknown'}:{normalized_email}",
        limit=settings.login_rate_limit_per_minute,
        window_seconds=60,
        settings=settings,
        db=db,
        ip_address=ip_address,
    )
    now = datetime.now(UTC)
    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.email == normalized_email)
    )
    if user is not None and user.locked_until is not None and ensure_utc(user.locked_until) > now:
        record_security_event(
            db,
            event_type="LOGIN_BLOCKED_LOCKED",
            severity=SecurityEventSeverity.WARN,
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            commit=True,
        )
        raise AnytimeError(
            code="ACCOUNT_LOCKED",
            message="Too many failed login attempts. Try again later.",
            status_code=429,
        )

    if user is None or not verify_password(payload.password, user.password_hash):
        if user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.login_lockout_threshold:
                user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
                record_security_event(
                    db,
                    event_type="LOGIN_LOCKED",
                    severity=SecurityEventSeverity.WARN,
                    user_id=user.id,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    details={"attempts": user.failed_login_attempts},
                    commit=True,
                )
            else:
                record_security_event(
                    db,
                    event_type="LOGIN_FAILED",
                    severity=SecurityEventSeverity.INFO,
                    user_id=user.id,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    details={"attempts": user.failed_login_attempts},
                    commit=True,
                )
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
    if user.suspended_at is not None:
        raise AnytimeError(
            code="ACCOUNT_SUSPENDED",
            message="Account access has been suspended by moderation.",
            status_code=403,
        )

    roles = [UserRole(r.role) for r in user.role_assignments if r.is_active]
    if not roles:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Account has no active roles.",
            status_code=403,
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    tokens = _issue_session_tokens(
        db,
        user=user,
        roles=roles,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    record_security_event(
        db,
        event_type="LOGIN_SUCCESS",
        severity=SecurityEventSeverity.INFO,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return AuthResponse(tokens=tokens, user=serialize_user_summary(user))


def refresh_session(
    db: Session,
    *,
    payload: RefreshRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Rotate refresh token atomically with replay/reuse detection."""
    enforce_rate_limit(
        scope="auth_refresh",
        identifier=ip_address or "unknown",
        limit=settings.auth_rate_limit_per_minute * 2,
        window_seconds=60,
        settings=settings,
        db=db,
        ip_address=ip_address,
    )
    now = datetime.now(UTC)
    token_digest = hash_token(payload.refresh_token)
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.refresh_token_hash == token_digest)
        .with_for_update()
    )
    if session is None:
        # Check if an already-rotated refresh token was replayed (token theft indicator).
        reused_session = db.scalar(
            select(AuthSession)
            .where(AuthSession.previous_refresh_token_hash == token_digest)
            .with_for_update()
        )
        if reused_session is not None:
            reused_session.revoked_at = now
            reused_session.revoked_reason = "REFRESH_REUSE_DETECTED"
            record_security_event(
                db,
                event_type="REFRESH_REUSE_DETECTED",
                severity=SecurityEventSeverity.CRITICAL,
                user_id=reused_session.user_id,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"session_id": str(reused_session.id)},
                commit=True,
            )
            raise AnytimeError(
                code="SESSION_REVOKED",
                message="Refresh token reuse detected. Session has been revoked.",
                status_code=401,
            )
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
    if ensure_utc(session.expires_at) <= now:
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
    if user.suspended_at is not None:
        raise AnytimeError(
            code="ACCOUNT_SUSPENDED",
            message="Account access has been suspended by moderation.",
            status_code=403,
        )

    roles = [UserRole(r.role) for r in user.role_assignments if r.is_active]
    new_raw_refresh = generate_opaque_token()
    session.previous_refresh_token_hash = session.refresh_token_hash
    session.refresh_token_hash = hash_token(new_raw_refresh)
    session.active_role = user.active_role
    session.rotated_at = now
    session.last_used_at = now
    if user_agent:
        session.user_agent = user_agent[:255]
    if ip_address:
        session.ip_address = ip_address[:64]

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


def list_active_sessions(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> list[AuthSessionOut]:
    """List current and recent sessions owned strictly by the authenticated user."""
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(AuthSession)
            .where(AuthSession.user_id == auth_ctx.user.id)
            .order_by(AuthSession.created_at.desc())
            .limit(25)
        ).all()
    )
    result: list[AuthSessionOut] = []
    for sess in rows:
        if sess.revoked_at is not None and (now - ensure_utc(sess.revoked_at)) > timedelta(days=7):
            continue
        result.append(
            AuthSessionOut(
                id=sess.id,
                active_role=UserRole(sess.active_role),
                user_agent=sess.user_agent,
                masked_ip=mask_ip_address(sess.ip_address),
                is_current=sess.id == auth_ctx.session.id,
                created_at=ensure_utc(sess.created_at),
                last_used_at=ensure_utc(sess.last_used_at) if sess.last_used_at else None,
                rotated_at=ensure_utc(sess.rotated_at) if sess.rotated_at else None,
                expires_at=ensure_utc(sess.expires_at),
                revoked_at=ensure_utc(sess.revoked_at) if sess.revoked_at else None,
                revoked_reason=sess.revoked_reason,
            )
        )
    return result


def revoke_single_session(
    db: Session,
    *,
    auth_ctx: AuthContext,
    session_id: UUID,
) -> None:
    """Revoke one session belonging strictly to the caller (prevents BOLA/IDOR)."""
    sess = db.scalar(select(AuthSession).where(AuthSession.id == session_id))
    if sess is None or sess.user_id != auth_ctx.user.id:
        raise AnytimeError(
            code="SESSION_NOT_FOUND",
            message="Session was not found for this account.",
            status_code=404,
        )
    if sess.revoked_at is None:
        sess.revoked_at = datetime.now(UTC)
        sess.revoked_reason = "USER_REVOKED"
        record_security_event(
            db,
            event_type="SESSION_REVOKED",
            severity=SecurityEventSeverity.INFO,
            user_id=auth_ctx.user.id,
            details={"revoked_session_id": str(sess.id)},
        )
        db.commit()


def revoke_other_sessions(
    db: Session,
    *,
    auth_ctx: AuthContext,
) -> SessionRevokeAckResponse:
    """Revoke all other active sessions while keeping the caller's current session active."""
    now = datetime.now(UTC)
    others = list(
        db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == auth_ctx.user.id,
                AuthSession.id != auth_ctx.session.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
    )
    for sess in others:
        sess.revoked_at = now
        sess.revoked_reason = "USER_REVOKED_OTHERS"
    record_security_event(
        db,
        event_type="OTHER_SESSIONS_REVOKED",
        severity=SecurityEventSeverity.INFO,
        user_id=auth_ctx.user.id,
        details={"revoked_count": len(others)},
    )
    db.commit()
    return SessionRevokeAckResponse(
        revoked_count=len(others),
        message=f"Signed out from {len(others)} other session(s).",
    )


def change_password(
    db: Session,
    *,
    auth_ctx: AuthContext,
    payload: ChangePasswordRequest,
) -> SessionRevokeAckResponse:
    """Verify current password, update Argon2 hash, and revoke other active sessions."""
    if not verify_password(payload.current_password, auth_ctx.user.password_hash):
        record_security_event(
            db,
            event_type="PASSWORD_CHANGE_FAILED",
            severity=SecurityEventSeverity.WARN,
            user_id=auth_ctx.user.id,
            commit=True,
        )
        raise AnytimeError(
            code="INVALID_CREDENTIALS",
            message="Current password is incorrect.",
            status_code=400,
        )
    now = datetime.now(UTC)
    auth_ctx.user.password_hash = hash_password(payload.new_password)
    others = list(
        db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == auth_ctx.user.id,
                AuthSession.id != auth_ctx.session.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
    )
    for sess in others:
        sess.revoked_at = now
        sess.revoked_reason = "PASSWORD_CHANGED"
    record_security_event(
        db,
        event_type="PASSWORD_CHANGED",
        severity=SecurityEventSeverity.INFO,
        user_id=auth_ctx.user.id,
        details={"other_sessions_revoked": len(others)},
    )
    db.commit()
    return SessionRevokeAckResponse(
        revoked_count=len(others),
        message="Password updated and other active sessions revoked.",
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
    settings: Settings | None = None,
    ip_address: str | None = None,
) -> str | None:
    """Create a password reset token record if the email exists; return raw token for dispatch."""
    normalized_email = payload.email.strip().lower()
    resolved_settings = settings or get_settings()
    enforce_rate_limit(
        scope="auth_pw_reset_ip",
        identifier=ip_address or "unknown",
        limit=max(resolved_settings.auth_rate_limit_per_minute, 1),
        window_seconds=300,
        settings=resolved_settings,
        db=db,
        ip_address=ip_address,
    )
    enforce_rate_limit(
        scope="auth_pw_reset",
        identifier=f"{ip_address or 'unknown'}:{normalized_email}",
        limit=max(resolved_settings.login_rate_limit_per_minute, 1),
        window_seconds=300,
        settings=resolved_settings,
        db=db,
        ip_address=ip_address,
    )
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
        user.email_verified = True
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
