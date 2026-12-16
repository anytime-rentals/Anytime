from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.core.enums import AdminPermissionScope, UserRole
from app.core.exceptions import AnytimeError
from app.core.security import decode_access_token
from app.database import get_db
from app.models import AuthSession, User

_bearer_scheme = HTTPBearer(auto_error=False)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass(frozen=True)
class AuthContext:
    """Verified request authentication context."""

    user: User
    session: AuthSession
    roles: list[UserRole]
    active_role: UserRole
    admin_scopes: list[AdminPermissionScope]


def get_current_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Validate Bearer JWT, verify active session & user, and resolve RBAC roles."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AnytimeError(
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided.",
            status_code=401,
        )

    payload = decode_access_token(credentials.credentials, settings)
    try:
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except ValueError as exc:
        raise AnytimeError(
            code="INVALID_TOKEN",
            message="Invalid token subject or session identifier.",
            status_code=401,
        ) from exc

    now = datetime.now(UTC)
    session = db.scalar(select(AuthSession).where(AuthSession.id == session_id))
    if session is None or session.user_id != user_id:
        raise AnytimeError(
            code="SESSION_NOT_FOUND",
            message="Authentication session is no longer valid.",
            status_code=401,
        )
    if session.revoked_at is not None:
        raise AnytimeError(
            code="SESSION_REVOKED",
            message="Authentication session has been revoked.",
            status_code=401,
        )
    if ensure_utc(session.expires_at) <= now:
        raise AnytimeError(
            code="SESSION_EXPIRED",
            message="Authentication session has expired.",
            status_code=401,
        )

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments),
            selectinload(User.delivery_partner_profile),
        )
        .where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise AnytimeError(
            code="USER_INACTIVE",
            message="User account is inactive or unavailable.",
            status_code=401,
        )
    if user.suspended_at is not None:
        raise AnytimeError(
            code="ACCOUNT_SUSPENDED",
            message="Account access has been suspended by moderation.",
            status_code=403,
        )

    granted_roles = [
        UserRole(assignment.role)
        for assignment in user.role_assignments
        if assignment.is_active
    ]
    if not granted_roles:
        raise AnytimeError(
            code="FORBIDDEN",
            message="User has no active roles assigned.",
            status_code=403,
        )

    admin_scopes: list[AdminPermissionScope] = []
    for assignment in user.role_assignments:
        if assignment.is_active and assignment.role == UserRole.ADMIN.value:
            raw_scope = assignment.admin_scope or AdminPermissionScope.SUPER_ADMIN.value
            try:
                admin_scopes.append(AdminPermissionScope(raw_scope))
            except ValueError:
                admin_scopes.append(AdminPermissionScope.OPERATIONS)

    active_role = UserRole(user.active_role)
    if active_role not in granted_roles:
        active_role = granted_roles[0]

    # Track session activity with a 60s write-throttle to protect DB throughput under load.
    if session.last_used_at is None or (now - ensure_utc(session.last_used_at)) > timedelta(
        seconds=60
    ):
        session.last_used_at = now
        db.flush()

    return AuthContext(
        user=user,
        session=session,
        roles=granted_roles,
        active_role=active_role,
        admin_scopes=admin_scopes,
    )


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthContext], AuthContext]:
    """Dependency enforcing that the authenticated user holds at least one allowed role."""

    def _checker(
        auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    ) -> AuthContext:
        if not any(role in auth_ctx.roles for role in allowed_roles):
            raise AnytimeError(
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
                status_code=403,
            )
        return auth_ctx

    return _checker


def require_admin_scopes(
    *allowed_scopes: AdminPermissionScope,
) -> Callable[[AuthContext], AuthContext]:
    """Enforce Admin role AND specific permission tier (SUPER_ADMIN passes all tiers)."""

    def _checker(
        auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.ADMIN))],
    ) -> AuthContext:
        if AdminPermissionScope.SUPER_ADMIN in auth_ctx.admin_scopes:
            return auth_ctx
        if not any(scope in auth_ctx.admin_scopes for scope in allowed_scopes):
            raise AnytimeError(
                code="INSUFFICIENT_ADMIN_SCOPE",
                message="Your administrator permission scope does not allow this sensitive action.",
                status_code=403,
            )
        return auth_ctx

    return _checker
