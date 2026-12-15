from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Service health check payload matching @anytime/shared-types."""

    status: Literal["ok", "degraded"]
    service: str
    environment: str
    version: str
    database: Literal["connected", "unavailable", "not_configured"]
    timestamp: datetime


class ApiErrorPayload(BaseModel):
    """Consistent error payload schema."""

    code: str
    message: str
    details: dict[str, Any] | None = None


class ApiResponse[T](BaseModel):
    """Generic response envelope."""

    data: T
    meta: dict[str, Any] | None = None
