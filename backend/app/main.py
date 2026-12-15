from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_v1_router
from app.config import Settings, get_settings
from app.core import register_exception_handlers
from app.schemas import HealthResponse
from app.services import build_health_status


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    resolved_settings = settings or get_settings()

    application = FastAPI(
        title=f"{resolved_settings.app_name} API",
        version=resolved_settings.app_version,
        description="Rental-only peer-to-peer marketplace API",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_v1_router, prefix=resolved_settings.api_v1_prefix)

    @application.get("/health", response_model=HealthResponse, tags=["health"])
    def root_health() -> HealthResponse:
        return build_health_status(resolved_settings, check_db=False)

    return application


app = create_app()
