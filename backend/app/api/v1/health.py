from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.config import Settings, get_settings
from app.schemas import HealthResponse
from app.services import build_health_status
from app.services.health_service import build_readiness_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(
    settings: Annotated[Settings, Depends(get_settings)],
    check_db: Annotated[
        bool, Query(description="Verify live database connectivity")
    ] = False,
) -> HealthResponse:
    """Return service readiness and optional database connectivity."""
    return build_health_status(settings, check_db=check_db)


@router.get("/health/live", response_model=HealthResponse)
def get_liveness(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Fast process liveness probe."""
    return build_health_status(settings, check_db=False)


@router.get("/health/ready")
def get_readiness(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    """Verify PostgreSQL, Redis, and object storage readiness."""
    return build_readiness_status(settings)
