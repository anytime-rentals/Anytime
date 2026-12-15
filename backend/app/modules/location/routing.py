from typing import Protocol

from app.config import Settings
from app.modules.delivery.pricing_service import (
    DistanceProviderProtocol,
    HaversineDistanceProvider,
)
from app.schemas import RouteEstimateOut


class RoutingProviderProtocol(Protocol):
    """Provider abstraction for route geometry and distance estimation."""

    def estimate_route(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> RouteEstimateOut: ...


class HaversineRoutingProvider:
    """Approximate straight-line distance provider wrapping HaversineDistanceProvider."""

    def __init__(
        self,
        distance_provider: DistanceProviderProtocol | None = None,
    ) -> None:
        self._distance_provider = distance_provider or HaversineDistanceProvider()

    def estimate_route(
        self,
        *,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> RouteEstimateOut:
        distance_km = round(
            self._distance_provider.estimate_distance_km(
                origin_lat=origin_lat,
                origin_lng=origin_lng,
                dest_lat=dest_lat,
                dest_lng=dest_lng,
            ),
            2,
        )
        return RouteEstimateOut(
            provider="haversine",
            is_approximate=True,
            eta_available=False,
            distance_km=distance_km,
            distance_label=(
                f"Approx. {distance_km} km straight-line (Haversine; road ETA unavailable)"
            ),
            geometry=[[origin_lng, origin_lat], [dest_lng, dest_lat]],
        )


def get_routing_provider(settings: Settings) -> RoutingProviderProtocol:
    """Resolve configured RoutingProvider implementation."""
    _ = settings.routing_provider
    return HaversineRoutingProvider()
