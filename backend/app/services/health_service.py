from datetime import UTC, datetime

from app.config import Settings
from app.database import check_database_health
from app.schemas import HealthResponse
from app.services.redis_service import check_redis_health
from app.services.storage import get_storage_provider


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


def build_readiness_status(settings: Settings) -> dict[str, object]:
    """Probe PostgreSQL, Redis, and private MinIO/S3 storage."""
    db_status = check_database_health()
    redis_info = check_redis_health(settings)
    storage_status = "connected"
    try:
        storage = get_storage_provider(settings)
        storage.ensure_private_bucket()
    except Exception:
        storage_status = "unavailable"
    overall = (
        "ok"
        if db_status == "connected"
        and redis_info["status"] in ("connected", "not_configured")
        and storage_status == "connected"
        else "degraded"
    )
    return {
        "status": overall,
        "database": db_status,
        "redis": redis_info,
        "storage": storage_status,
        "timestamp": datetime.now(UTC).isoformat(),
    }
