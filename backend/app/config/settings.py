from functools import lru_cache
from typing import Annotated

from pydantic import field_validator, model_validator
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
        "http://localhost:3003",
    ]
    cors_web_host: str | None = None
    cors_delivery_host: str | None = None
    cors_admin_host: str | None = None

    database_url: str = (
        "postgresql+psycopg://anytime:anytime_dev_password@localhost:5432/anytime_db"
    )
    db_pool_size: int = 20
    db_max_overflow: int = 20
    db_pool_timeout_seconds: int = 15
    db_pool_recycle_seconds: int = 1800
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "replace-with-a-strong-32-char-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    max_request_body_bytes: int = 26214400
    login_rate_limit_per_minute: int = 15
    login_lockout_threshold: int = 5
    login_lockout_minutes: int = 15
    auth_rate_limit_per_minute: int = 20
    chat_rate_limit_per_minute: int = 45
    chat_retention_days: int = 30
    notification_retention_days: int = 90
    kyc_retention_days: int = 90
    ws_max_connections_per_user: int = 10
    ws_max_payload_bytes: int = 8192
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

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        for host_val in (self.cors_web_host, self.cors_delivery_host, self.cors_admin_host):
            if host_val and host_val.strip():
                origin = (
                    host_val.strip()
                    if host_val.strip().startswith(("http://", "https://"))
                    else f"https://{host_val.strip()}"
                )
                if origin not in self.cors_origins:
                    self.cors_origins.append(origin)
        env = self.app_env.lower().strip()
        if env in ("production", "staging"):
            if "replace-with" in self.jwt_secret_key or len(self.jwt_secret_key) < 32:
                raise ValueError(
                    "Strong JWT_SECRET_KEY (>=32 chars) is required in production/staging."
                )
            if self.storage_secret_key == "minioadmin":
                raise ValueError(
                    "Default STORAGE_SECRET_KEY is not allowed in production/staging."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
