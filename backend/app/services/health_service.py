from datetime import UTC, datetime

from app.config import Settings
from app.database import check_database_health
from app.schemas import HealthResponse


def build_health_status(
    settings: Settings,
    *,
    check_db: bool = True,
) -> HealthResponse:
    """Build current service and database health snapshot."""
    db_status = check_database_health() if check_db else "not_configured"
    overall_status = "ok" if db_status in ("connected", "not_configured") else "degraded"
    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        database=db_status,
        timestamp=datetime.now(UTC),
    )
