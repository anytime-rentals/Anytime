"""Distributed Redis wrapper for rate limiting, Pub/Sub fan-out, presence, and TTL caching."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from typing import Any

import redis
import redis.asyncio as aioredis

from app.config import Settings, get_settings

logger = logging.getLogger("anytime.redis")

_sync_client: redis.Redis | None = None
_async_clients: dict[int, aioredis.Redis] = {}
_async_pubsub_clients: dict[int, aioredis.Redis] = {}
_client_lock = threading.Lock()

# Thread-safe in-memory fallback strictly for unit/offline environments where Redis is unreachable.
_fallback_lock = threading.Lock()
_fallback_rate_counters: dict[str, tuple[int, float]] = {}
_fallback_cache: dict[str, tuple[str, float]] = {}


def get_sync_redis(settings: Settings | None = None) -> redis.Redis | None:
    """Return lazily initialized bounded synchronous Redis client."""
    global _sync_client
    resolved = settings or get_settings()
    if not resolved.redis_url:
        return None
    with _client_lock:
        if _sync_client is None:
            _sync_client = redis.Redis.from_url(
                resolved.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                max_connections=50,
            )
        return _sync_client


def get_async_redis(settings: Settings | None = None) -> aioredis.Redis | None:
    """Return lazily initialized bounded asynchronous Redis client scoped to current event loop."""
    resolved = settings or get_settings()
    if not resolved.redis_url:
        return None
    try:
        loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        loop_id = 0
    client = _async_clients.get(loop_id)
    if client is None:
        client = aioredis.Redis.from_url(
            resolved.redis_url,
            decode_responses=True,
            socket_connect_timeout=3.0,
            socket_timeout=3.0,
            socket_keepalive=True,
            max_connections=50,
        )
        _async_clients[loop_id] = client
    return client


def get_async_pubsub_redis(settings: Settings | None = None) -> aioredis.Redis | None:
    """Return persistent async Redis client for long-lived Pub/Sub subscriptions."""
    resolved = settings or get_settings()
    if not resolved.redis_url:
        return None
    try:
        loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        loop_id = 0
    client = _async_pubsub_clients.get(loop_id)
    if client is None:
        client = aioredis.Redis.from_url(
            resolved.redis_url,
            decode_responses=True,
            socket_connect_timeout=5.0,
            socket_timeout=None,
            socket_keepalive=True,
            health_check_interval=30,
            max_connections=10,
        )
        _async_pubsub_clients[loop_id] = client
    return client


def reset_redis_clients() -> None:
    """Close and reset Redis clients (for test teardown / config reloads)."""
    global _sync_client
    with _client_lock:
        if _sync_client is not None:
            try:
                _sync_client.close()
            except Exception:
                pass
            _sync_client = None
        _async_clients.clear()
        _async_pubsub_clients.clear()


def check_redis_health(settings: Settings | None = None) -> dict[str, object]:
    """Ping Redis cleanly and report latency without leaking connection strings."""
    client = get_sync_redis(settings)
    if client is None:
        return {"status": "not_configured", "latency_ms": None}
    started = time.perf_counter()
    try:
        client.ping()
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return {"status": "connected", "latency_ms": elapsed_ms}
    except Exception as exc:
        logger.warning("Redis health check failed: %s", type(exc).__name__)
        return {"status": "unavailable", "latency_ms": None}


def check_rate_limit(
    *,
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
    settings: Settings | None = None,
) -> tuple[bool, int, int]:
    """Check and increment distributed sliding-window rate limit.

    Returns (allowed, current_count, retry_after_seconds).
    """
    bucket = int(time.time() // window_seconds)
    redis_key = f"ratelimit:{scope}:{identifier}:{bucket}"
    client = get_sync_redis(settings)

    if client is not None:
        try:
            pipe = client.pipeline()
            pipe.incr(redis_key, 1)
            pipe.expire(redis_key, window_seconds + 2)
            results = pipe.execute()
            count = int(results[0])
            ttl = max(1, int(window_seconds - (time.time() % window_seconds)))
            return count <= limit, count, ttl
        except Exception as exc:
            logger.debug("Redis rate-limit fallback active (%s)", type(exc).__name__)

    now = time.time()
    expires_at = (bucket + 1) * window_seconds
    with _fallback_lock:
        expired = [k for k, (_, exp) in _fallback_rate_counters.items() if exp <= now]
        for k in expired:
            del _fallback_rate_counters[k]
        prev_count, _ = _fallback_rate_counters.get(redis_key, (0, expires_at))
        next_count = prev_count + 1
        _fallback_rate_counters[redis_key] = (next_count, expires_at)
        ttl = max(1, int(expires_at - now))
        return next_count <= limit, next_count, ttl


def cache_get_json(key: str, settings: Settings | None = None) -> Any | None:
    """Read JSON payload from Redis cache with explicit TTL awareness."""
    client = get_sync_redis(settings)
    if client is not None:
        try:
            raw = client.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            pass
    now = time.time()
    with _fallback_lock:
        entry = _fallback_cache.get(key)
        if not entry:
            return None
        raw, exp = entry
        if exp <= now:
            del _fallback_cache[key]
            return None
        return json.loads(raw)


def cache_set_json(
    key: str,
    value: Any,
    *,
    ttl_seconds: int = 300,
    settings: Settings | None = None,
) -> None:
    """Write JSON payload to Redis cache with mandatory explicit TTL."""
    payload = json.dumps(value, default=str)
    client = get_sync_redis(settings)
    if client is not None:
        try:
            client.setex(key, ttl_seconds, payload)
            return
        except Exception:
            pass
    with _fallback_lock:
        _fallback_cache[key] = (payload, time.time() + ttl_seconds)


def cache_delete(key: str, settings: Settings | None = None) -> None:
    """Explicitly invalidate cached entry across Redis and fallback."""
    client = get_sync_redis(settings)
    if client is not None:
        try:
            client.delete(key)
        except Exception:
            pass
    with _fallback_lock:
        _fallback_cache.pop(key, None)


def set_presence(
    *,
    namespace: str,
    entity_id: str,
    user_id: str,
    online: bool,
    ttl_seconds: int = 120,
    settings: Settings | None = None,
) -> None:
    """Track ephemeral user presence for chat/delivery WebSockets with TTL."""
    client = get_sync_redis(settings)
    if client is None:
        return
    key = f"presence:{namespace}:{entity_id}:{user_id}"
    try:
        if online:
            client.setex(key, ttl_seconds, "1")
        else:
            client.delete(key)
    except Exception:
        pass


def get_online_user_ids(
    *,
    namespace: str,
    entity_id: str,
    candidate_user_ids: list[str],
    settings: Settings | None = None,
) -> list[str]:
    """Return subset of participant user IDs currently marked online in Redis."""
    if not candidate_user_ids:
        return []
    client = get_sync_redis(settings)
    if client is None:
        return []
    try:
        keys = [f"presence:{namespace}:{entity_id}:{uid}" for uid in candidate_user_ids]
        vals = client.mget(keys)
        return [
            uid for uid, val in zip(candidate_user_ids, vals, strict=False) if val == "1"
        ]
    except Exception:
        return []


def publish_pubsub_sync(
    channel: str,
    message: dict[str, Any],
    settings: Settings | None = None,
) -> bool:
    """Publish JSON event on Redis Pub/Sub from synchronous route handlers."""
    client = get_sync_redis(settings)
    if client is None:
        return False
    try:
        client.publish(channel, json.dumps(message, default=str))
        return True
    except Exception as exc:
        logger.debug("Redis publish failed on %s: %s", channel, type(exc).__name__)
        return False


async def publish_pubsub_async(
    channel: str,
    message: dict[str, Any],
    settings: Settings | None = None,
) -> bool:
    """Publish JSON event on Redis Pub/Sub from async WebSocket handlers."""
    client = get_async_redis(settings)
    if client is None:
        return False
    try:
        await client.publish(channel, json.dumps(message, default=str))
        return True
    except Exception as exc:
        logger.debug("Async Redis publish failed on %s: %s", channel, type(exc).__name__)
        return False


def reset_rate_limits(*, include_redis: bool = False, settings: Settings | None = None) -> None:
    """Reset in-memory rate-limit counters and optionally test Redis rate-limit keys."""
    with _fallback_lock:
        _fallback_rate_counters.clear()
        _fallback_cache.clear()
    if include_redis:
        client = get_sync_redis(settings)
        if client is not None:
            try:
                keys = list(client.scan_iter(match="ratelimit:*", count=500))
                if keys:
                    client.delete(*keys)
            except Exception:
                pass
