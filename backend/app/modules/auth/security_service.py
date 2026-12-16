"""Redacted security event audit logger and distributed rate-limit guards."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.enums import SecurityEventSeverity
from app.core.exceptions import AnytimeError
from app.models import SecurityEvent
from app.services.observability import observability, redact_sensitive_dict
from app.services.redis_service import check_rate_limit


def mask_ip_address(ip_address: str | None) -> str | None:
    """Mask last octet/segment of IP addresses for UI display without exposing full IP."""
    if not ip_address:
        return None
    if "." in ip_address:
        parts = ip_address.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.{parts[1]}.{parts[2]}.xxx"
    if ":" in ip_address:
        parts = ip_address.split(":")
        if len(parts) > 2:
            return ":".join(parts[:2]) + ":xxxx"
    return "masked"


def record_security_event(
    db: Session,
    *,
    event_type: str,
    severity: SecurityEventSeverity = SecurityEventSeverity.INFO,
    user_id: UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> SecurityEvent:
    """Persist an auditable security event with mandatory sensitive-field redaction."""
    evt = SecurityEvent(
        user_id=user_id,
        event_type=event_type,
        severity=severity.value,
        ip_address=ip_address[:64] if ip_address else None,
        user_agent=user_agent[:255] if user_agent else None,
        request_id=request_id[:64] if request_id else None,
        details_json=redact_sensitive_dict(details),
    )
    db.add(evt)
    observability.record_security_event()
    if commit:
        db.commit()
    return evt


def enforce_rate_limit(
    *,
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int = 60,
    settings: Settings | None = None,
    db: Session | None = None,
    user_id: UUID | None = None,
    ip_address: str | None = None,
) -> None:
    """Enforce Redis-backed rate limit and log violations cleanly."""
    allowed, _count, retry_after = check_rate_limit(
        scope=scope,
        identifier=identifier,
        limit=limit,
        window_seconds=window_seconds,
        settings=settings,
    )
    if not allowed:
        if db is not None:
            record_security_event(
                db,
                event_type="RATE_LIMIT_HIT",
                severity=SecurityEventSeverity.WARN,
                user_id=user_id,
                ip_address=ip_address,
                details={"scope": scope, "retry_after_seconds": retry_after},
                commit=True,
            )
        raise AnytimeError(
            code="RATE_LIMIT_EXCEEDED",
            message=f"Too many requests for {scope}. Retry after {retry_after} seconds.",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )
