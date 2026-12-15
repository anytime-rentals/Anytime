from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ANYTIME"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    api_v1_prefix: str = "/api/v1"
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
    ]

    database_url: str = (
        "postgresql+psycopg://anytime:anytime_dev_password@localhost:5432/anytime_db"
    )
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "replace-with-a-strong-32-char-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    otp_expiry_seconds: int = 300
    otp_length: int = 6
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 30
    expose_dev_otp: bool = False
    handover_code_expiry_seconds: int = 300
    handover_code_length: int = 6
    handover_max_attempts: int = 5
    handover_resend_cooldown_seconds: int = 15
    handover_verify_cooldown_seconds: int = 15
    negotiation_expiry_hours: int = 48

    storage_endpoint: str = "http://localhost:9000"
    storage_public_endpoint: str | None = None
    storage_bucket: str = "anytime-media"
    storage_access_key: str = "minioadmin"
    storage_secret_key: str = "minioadmin"
    storage_region: str = "us-east-1"
    storage_presigned_upload_expiry_seconds: int = 300
    storage_presigned_download_expiry_seconds: int = 120
    storage_backend_mode: str = "s3"

    evidence_upload_rate_limit_per_minute: int = 20
    dispute_create_rate_limit_per_hour: int = 10

    map_tile_url: str = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    map_attribution: str = "© OpenStreetMap contributors"
    geocoding_provider: str = "nominatim"
    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "AnytimeMarketplace/0.1 (rental-platform@anytime.local)"
    nominatim_min_interval_seconds: float = 1.0
    nominatim_cache_ttl_seconds: int = 3600
    routing_provider: str = "haversine"
    tracking_stale_after_seconds: int = 90
    tracking_min_interval_seconds: int = 5
    tracking_min_distance_meters: float = 10.0

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
