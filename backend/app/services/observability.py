"""Structured logging redaction and real-time API/DB/Redis/WS observability metrics."""

from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque
from typing import Any

from app.config import Settings
from app.database import check_database_health, get_pool_metrics
from app.services.redis_service import check_redis_health

SENSITIVE_KEYS = {
    "password",
    "current_password",
    "new_password",
    "password_hash",
    "access_token",
    "refresh_token",
    "token",
    "authorization",
    "cookie",
    "otp",
    "dev_otp",
    "handover_code",
    "rental_pass_token",
    "secret",
    "jwt_secret_key",
    "storage_secret_key",
    "pickup_address",
    "delivery_address",
    "document_object_key",
    "upload_url",
    "download_url",
}


def redact_sensitive_dict(data: dict[str, Any] | None) -> dict[str, Any]:
    """Deep-redact sensitive fields before storing or logging audit/security metadata."""
    if not data:
        return {}
    redacted: dict[str, Any] = {}
    for k, v in data.items():
        lk = k.lower()
        if lk in SENSITIVE_KEYS or any(
            s in lk for s in ("password", "secret", "token", "otp", "handover_code")
        ):
            redacted[k] = "[REDACTED]"
        elif isinstance(v, dict):
            redacted[k] = redact_sensitive_dict(v)
        else:
            redacted[k] = v
    return redacted


class ObservabilityCollector:
    """Bounded in-memory telemetry collector for live Admin & load-test metrics."""

    def __init__(self, max_samples: int = 2000) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self._ws_delivery_ms: deque[float] = deque(maxlen=500)
        self._requests_total = 0
        self._status_2xx = 0
        self._status_4xx = 0
        self._status_5xx = 0
        self._rate_limit_hits = 0
        self._storage_errors = 0
        self._ws_active_connections = 0
        self._ws_messages_total = 0
        self._security_events_total = 0

    def record_http_request(self, *, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._requests_total += 1
            self._latencies_ms.append(duration_ms)
            if 200 <= status_code < 400:
                self._status_2xx += 1
            elif 400 <= status_code < 500:
                self._status_4xx += 1
            elif status_code >= 500:
                self._status_5xx += 1
            if status_code == 429:
                self._rate_limit_hits += 1

    def record_ws_connect(self, delta: int) -> None:
        with self._lock:
            self._ws_active_connections = max(0, self._ws_active_connections + delta)

    def record_ws_message(self, delivery_ms: float | None = None) -> None:
        with self._lock:
            self._ws_messages_total += 1
            if delivery_ms is not None and delivery_ms >= 0:
                self._ws_delivery_ms.append(delivery_ms)

    def record_storage_error(self) -> None:
        with self._lock:
            self._storage_errors += 1

    def record_security_event(self) -> None:
        with self._lock:
            self._security_events_total += 1

    @staticmethod
    def _percentile(sorted_vals: list[float], pct: float) -> float:
        if not sorted_vals:
            return 0.0
        idx = min(
            len(sorted_vals) - 1,
            max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1),
        )
        return round(sorted_vals[idx], 2)

    def snapshot(self, settings: Settings) -> dict[str, Any]:
        with self._lock:
            sorted_lat = sorted(self._latencies_ms)
            sorted_ws = sorted(self._ws_delivery_ms)
            http_stats = {
                "requests_total": self._requests_total,
                "status_2xx_3xx": self._status_2xx,
                "status_4xx": self._status_4xx,
                "status_5xx": self._status_5xx,
                "rate_limit_hits": self._rate_limit_hits,
                "p50_ms": self._percentile(sorted_lat, 50),
                "p95_ms": self._percentile(sorted_lat, 95),
                "p99_ms": self._percentile(sorted_lat, 99),
            }
            ws_stats = {
                "active_connections": self._ws_active_connections,
                "messages_delivered_total": self._ws_messages_total,
                "p50_delivery_ms": self._percentile(sorted_ws, 50),
                "p95_delivery_ms": self._percentile(sorted_ws, 95),
            }
            storage_errs = self._storage_errors
            sec_events = self._security_events_total
            uptime_seconds = round(time.time() - self._started_at, 1)

        return {
            "uptime_seconds": uptime_seconds,
            "http": http_stats,
            "database": {
                "health": check_database_health(),
                "pool": get_pool_metrics(),
            },
            "redis": check_redis_health(settings),
            "websocket": ws_stats,
            "storage": {"errors_total": storage_errs},
            "security": {"events_recorded_total": sec_events},
        }


observability = ObservabilityCollector()

_structured_logger = logging.getLogger("anytime.access")


def emit_structured_log(
    *,
    event: str,
    request_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
    status_code: int | None = None,
    duration_ms: float | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Emit structured log entry with automatic sensitive-key redaction."""
    payload = {
        "event": event,
        "request_id": request_id,
        "method": method,
        "path": path,
        "status_code": status_code,
        "duration_ms": round(duration_ms, 2) if duration_ms is not None else None,
        "extra": redact_sensitive_dict(extra),
    }
    _structured_logger.info("%s", payload)
