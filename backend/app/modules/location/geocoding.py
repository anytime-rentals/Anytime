import threading
import time
from typing import Protocol

import httpx

from app.config import Settings
from app.core.exceptions import AnytimeError
from app.schemas import GeocodeResponseOut, GeocodeResultOut
from app.services.redis_service import cache_get_json, cache_set_json


class GeocodingProviderProtocol(Protocol):
    """Provider abstraction for deliberate user-triggered address geocoding."""

    def search(
        self,
        *,
        query: str,
        city: str | None = None,
        limit: int = 5,
    ) -> GeocodeResponseOut: ...


class _NominatimRateLimiterAndCache:
    """Thread-safe 1 req/sec rate limiter and TTL cache respecting OSM Nominatim policy."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_request_monotonic: float = 0.0
        self._cache: dict[tuple[str, str, int], tuple[float, list[GeocodeResultOut]]] = {}

    def get_cached(
        self, key: tuple[str, str, int], *, now: float
    ) -> list[GeocodeResultOut] | None:
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            expires_at, results = entry
            if expires_at <= now:
                self._cache.pop(key, None)
                return None
            return list(results)

    def put_cached(
        self,
        key: tuple[str, str, int],
        results: list[GeocodeResultOut],
        *,
        ttl_seconds: int,
        now: float,
    ) -> None:
        with self._lock:
            if len(self._cache) >= 512:
                # Evict oldest entry cleanly without unbounded memory growth.
                oldest_key = min(self._cache.items(), key=lambda item: item[1][0])[0]
                self._cache.pop(oldest_key, None)
            self._cache[key] = (now + ttl_seconds, list(results))

    def wait_for_slot(self, *, min_interval_seconds: float) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_request_monotonic
            wait = min_interval_seconds - elapsed
            if wait > 0:
                time.sleep(wait)
            self._last_request_monotonic = time.monotonic()

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._last_request_monotonic = 0.0


_shared_nominatim_state = _NominatimRateLimiterAndCache()


def clear_geocoding_cache() -> None:
    """Reset shared geocoding cache/throttle state (primarily for tests)."""
    _shared_nominatim_state.clear()


class NominatimGeocodingProvider:
    """OSM Nominatim deliberate search proxy with 1 req/sec throttling and caching."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def search(
        self,
        *,
        query: str,
        city: str | None = None,
        limit: int = 5,
    ) -> GeocodeResponseOut:
        cleaned_query = " ".join(query.strip().split())
        if len(cleaned_query) < 3:
            raise AnytimeError(
                code="VALIDATION_ERROR",
                message="Please enter at least 3 characters for address search.",
                status_code=422,
            )

        if self.settings.geocoding_provider.lower() == "disabled":
            raise AnytimeError(
                code="GEOCODING_UNAVAILABLE",
                message="Address search is disabled; enter address and drop pin manually.",
                status_code=503,
            )

        bounded_limit = max(1, min(limit, 5))
        normalized_city = " ".join((city or "").strip().lower().split())
        cache_key = (cleaned_query.lower(), normalized_city, bounded_limit)
        redis_key = f"geocode:{cache_key[0]}:{cache_key[1]}:{cache_key[2]}"
        now = time.monotonic()

        cached = _shared_nominatim_state.get_cached(cache_key, now=now)
        if cached is None:
            redis_cached = cache_get_json(redis_key, settings=self.settings)
            if isinstance(redis_cached, list):
                cached = [GeocodeResultOut.model_validate(item) for item in redis_cached]
        if cached is not None:
            return GeocodeResponseOut(
                query=cleaned_query,
                cached=True,
                attribution=self.settings.map_attribution,
                results=cached,
            )

        search_q = f"{cleaned_query}, {city.strip()}" if city and city.strip() else cleaned_query
        _shared_nominatim_state.wait_for_slot(
            min_interval_seconds=max(1.0, self.settings.nominatim_min_interval_seconds)
        )

        # Re-check cache in case another caller populated the identical query while waiting.
        cached_after_wait = _shared_nominatim_state.get_cached(cache_key, now=time.monotonic())
        if cached_after_wait is not None:
            return GeocodeResponseOut(
                query=cleaned_query,
                cached=True,
                attribution=self.settings.map_attribution,
                results=cached_after_wait,
            )

        base_url = self.settings.nominatim_base_url.rstrip("/")
        try:
            response = httpx.get(
                f"{base_url}/search",
                params={
                    "q": search_q,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": bounded_limit,
                },
                headers={
                    "User-Agent": self.settings.nominatim_user_agent,
                    "Accept": "application/json",
                },
                timeout=8.0,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            raise AnytimeError(
                code="GEOCODING_UNAVAILABLE",
                message=(
                    "OpenStreetMap Nominatim search is temporarily unavailable. "
                    "Please enter your address manually and adjust the pin on the map."
                ),
                status_code=503,
            ) from exc

        results: list[GeocodeResultOut] = []
        if isinstance(payload, list):
            for entry in payload[:bounded_limit]:
                if not isinstance(entry, dict):
                    continue
                try:
                    lat = float(entry["lat"])
                    lng = float(entry["lon"])
                except (KeyError, TypeError, ValueError):
                    continue
                addr = entry.get("address") if isinstance(entry.get("address"), dict) else {}
                found_city = (
                    addr.get("city")
                    or addr.get("town")
                    or addr.get("village")
                    or addr.get("state_district")
                )
                found_hood = (
                    addr.get("suburb")
                    or addr.get("neighbourhood")
                    or addr.get("quarter")
                    or addr.get("road")
                )
                results.append(
                    GeocodeResultOut(
                        display_name=str(entry.get("display_name") or search_q)[:300],
                        latitude=round(lat, 6),
                        longitude=round(lng, 6),
                        city=str(found_city)[:100] if found_city else None,
                        neighborhood=str(found_hood)[:100] if found_hood else None,
                        provider="nominatim",
                    )
                )

        ttl = max(60, self.settings.nominatim_cache_ttl_seconds)
        _shared_nominatim_state.put_cached(
            cache_key,
            results,
            ttl_seconds=ttl,
            now=time.monotonic(),
        )
        cache_set_json(
            redis_key,
            [r.model_dump(mode="json") for r in results],
            ttl_seconds=ttl,
            settings=self.settings,
        )
        return GeocodeResponseOut(
            query=cleaned_query,
            cached=False,
            attribution=self.settings.map_attribution,
            results=results,
        )


def get_geocoding_provider(settings: Settings) -> GeocodingProviderProtocol:
    """Resolve configured deliberate geocoding provider."""
    return NominatimGeocodingProvider(settings)
