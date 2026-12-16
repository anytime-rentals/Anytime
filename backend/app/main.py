from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_v1_router
from app.config import Settings, get_settings
from app.core import register_exception_handlers
from app.core.middleware import SecurityTelemetryMiddleware
from app.schemas import HealthResponse
from app.services import build_health_status
from app.services.realtime_service import realtime_broker


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    resolved_settings = settings or get_settings()
    is_prod = resolved_settings.app_env.lower().strip() == "production"

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await realtime_broker.start_listener(resolved_settings)
        try:
            yield
        finally:
            await realtime_broker.stop_listener()

    application = FastAPI(
        title=f"{resolved_settings.app_name} API",
        version=resolved_settings.app_version,
        description="Rental-only peer-to-peer marketplace API",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
    )
    application.add_middleware(SecurityTelemetryMiddleware, settings=resolved_settings)

    register_exception_handlers(application)
    application.include_router(api_v1_router, prefix=resolved_settings.api_v1_prefix)

    @application.get("/health", response_model=HealthResponse, tags=["health"])
    def root_health() -> HealthResponse:
        return build_health_status(resolved_settings, check_db=False)

    return application


app = create_app()
