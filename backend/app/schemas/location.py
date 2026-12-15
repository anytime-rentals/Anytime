from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import DeliveryLegStatus, DeliveryLegType


class MapRuntimeConfigOut(BaseModel):
    """Runtime map tile, attribution, geocoding, and tracking configuration."""

    map_tile_url: str
    map_attribution: str
    geocoding_provider: str
    geocoding_enabled: bool
    routing_provider: str
    tracking_stale_after_seconds: int
    tracking_min_interval_seconds: int
    tracking_min_distance_meters: float


class GeocodeResultOut(BaseModel):
    """Single deliberate address search match from OSM/Nominatim."""

    display_name: str
    latitude: float
    longitude: float
    city: str | None = None
    neighborhood: str | None = None
    provider: str = "nominatim"


class GeocodeResponseOut(BaseModel):
    """Cached and rate-limited geocoding response with mandatory OSM attribution."""

    query: str
    cached: bool
    attribution: str
    results: list[GeocodeResultOut]


class RoutePointOut(BaseModel):
    """Coordinate point with optional privacy-safe neighborhood/address label."""

    latitude: float
    longitude: float
    label: str | None = None


class RouteEstimateOut(BaseModel):
    """Approximate route output from RoutingProvider (explicitly disclaims road ETA)."""

    provider: str
    is_approximate: bool = True
    eta_available: bool = False
    distance_km: float
    distance_label: str
    geometry: list[list[float]]


class PartnerLocationUpdateRequest(BaseModel):
    """GPS telemetry update sent by assigned active Delivery Partner."""

    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    accuracy_meters: float | None = Field(default=None, ge=0.0, le=10000.0)
    recorded_at: datetime


class PartnerLocationOut(BaseModel):
    """Latest verified GPS position for an active delivery job."""

    latitude: float
    longitude: float
    accuracy_meters: float | None = None
    recorded_at: datetime
    received_at: datetime


class DeliveryTrackingOut(BaseModel):
    """Authorized live tracking view for Owner, Renter, assigned Partner, or Admin."""

    job_id: UUID
    job_code: str
    rental_id: UUID
    rental_code: str
    leg_type: DeliveryLegType
    status: DeliveryLegStatus
    tracking_active: bool
    tracking_allowed: bool
    is_stale: bool
    stale_after_seconds: int
    throttled: bool = False
    stopped_at: datetime | None = None
    origin: RoutePointOut | None = None
    destination: RoutePointOut | None = None
    partner_location: PartnerLocationOut | None = None
    route_estimate: RouteEstimateOut | None = None
    viewer_role: Literal["PARTICIPANT", "PARTNER", "ADMIN"]
    map_attribution: str
