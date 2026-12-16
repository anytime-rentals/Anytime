"""Pure ASGI security headers, request size guard, and latency telemetry middleware."""

from __future__ import annotations

import time
import uuid

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings
from app.services.observability import emit_structured_log, observability

_SENSITIVE_NO_STORE_PREFIXES = (
    "/api/v1/auth",
    "/api/v1/verifications",
    "/api/v1/handovers",
    "/api/v1/users/me",
    "/api/v1/admin",
)


class SecurityTelemetryMiddleware:
    """Enforce security headers, body size bounds, request IDs, and latency telemetry."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        headers_dict = {
            k.decode("latin-1").lower(): v.decode("latin-1")
            for k, v in scope.get("headers", [])
        }
        request_id = headers_dict.get("x-request-id") or str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id

        content_length_raw = headers_dict.get("content-length")
        if content_length_raw and content_length_raw.isdigit():
            if int(content_length_raw) > self.settings.max_request_body_bytes:
                resp = JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "PAYLOAD_TOO_LARGE",
                            "message": "Request payload exceeds maximum allowed size.",
                        }
                    },
                    headers={"X-Request-ID": request_id},
                )
                await resp(scope, receive, send)
                return

        path = scope.get("path", "")
        method = scope.get("method", "GET")
        captured_status = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal captured_status
            if message["type"] == "http.response.start":
                captured_status = int(message.get("status", 200))
                duration_ms = (time.perf_counter() - started) * 1000.0
                raw_headers = list(message.get("headers", []))
                raw_headers.extend(
                    [
                        (b"x-request-id", request_id.encode("latin-1")),
                        (b"x-response-time-ms", f"{duration_ms:.2f}".encode("latin-1")),
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"strict-origin-when-cross-origin"),
                        (
                            b"permissions-policy",
                            b"camera=(), microphone=(), geolocation=(self)",
                        ),
                        (b"x-xss-protection", b"0"),
                    ]
                )
                if any(path.startswith(p) for p in _SENSITIVE_NO_STORE_PREFIXES):
                    raw_headers.append((b"cache-control", b"no-store"))
                if self.settings.app_env.lower().strip() in ("production", "staging"):
                    raw_headers.append(
                        (
                            b"strict-transport-security",
                            b"max-age=31536000; includeSubDomains",
                        )
                    )
                message = {**message, "headers": raw_headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000.0
            observability.record_http_request(
                status_code=captured_status,
                duration_ms=duration_ms,
            )
            emit_structured_log(
                event="http_request",
                request_id=request_id,
                method=method,
                path=path,
                status_code=captured_status,
                duration_ms=duration_ms,
            )
