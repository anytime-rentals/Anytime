"""Multi-worker Redis Pub/Sub broker and WebSocket registry for real-time tracking & chat."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket

from app.config import Settings, get_settings
from app.services.observability import observability
from app.services.redis_service import (
    get_async_pubsub_redis,
    get_async_redis,
    publish_pubsub_async,
    publish_pubsub_sync,
)

logger = logging.getLogger("anytime.realtime")

_WORKER_ID = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"
_CHANNEL_PREFIX = "anytime:ws:"


@dataclass
class RoomConnection:
    """Registered WebSocket connection bound to a room key and user."""

    websocket: WebSocket
    user_id: uuid.UUID
    metadata: dict[str, Any]


class RedisRealtimeBroker:
    """Multi-worker WebSocket hub backed by Redis Pub/Sub with local immediate dispatch."""

    def __init__(self) -> None:
        self._rooms: dict[str, list[RoomConnection]] = {}
        self._user_counts: dict[str, int] = {}
        self._loop_locks: dict[int, asyncio.Lock] = {}
        self._listener_task: asyncio.Task[None] | None = None
        self._listener_loop_id: int | None = None
        self._main_loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None

    def _schedule_from_sync(self, coro: Any) -> None:
        """Dispatch async room actions even when called from sync AnyIO worker threads."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(coro)
            return
        except RuntimeError:
            pass
        main_loop = self._main_loop
        if main_loop is not None and not main_loop.is_closed():
            try:
                asyncio.run_coroutine_threadsafe(coro, main_loop)
                return
            except RuntimeError:
                pass
        coro.close()

    def _lock_for_loop(self) -> asyncio.Lock:
        loop_id = id(asyncio.get_running_loop())
        lock = self._loop_locks.get(loop_id)
        if lock is None:
            lock = asyncio.Lock()
            self._loop_locks[loop_id] = lock
        return lock

    async def start_listener(self, settings: Settings | None = None) -> None:
        """Start background Redis pattern subscription loop for cross-worker fan-out."""
        running_loop = asyncio.get_running_loop()
        self._main_loop = running_loop
        loop_id = id(running_loop)
        if (
            self._listener_task is not None
            and not self._listener_task.done()
            and self._listener_loop_id == loop_id
        ):
            return
        resolved = settings or get_settings()
        redis_client = get_async_redis(resolved)
        if redis_client is None:
            return
        self._stop_event = asyncio.Event()
        self._listener_loop_id = loop_id
        self._listener_task = asyncio.create_task(self._pubsub_loop(resolved))

    async def stop_listener(self) -> None:
        running_loop = asyncio.get_running_loop()
        loop_id = id(running_loop)
        if self._stop_event is not None:
            self._stop_event.set()
        if self._listener_task is not None:
            if self._listener_loop_id == loop_id:
                self._listener_task.cancel()
                try:
                    await self._listener_task
                except (asyncio.CancelledError, RuntimeError):
                    pass
            self._listener_task = None
            self._listener_loop_id = None
        if self._main_loop is running_loop:
            self._main_loop = None
        self._rooms.clear()
        self._user_counts.clear()

    async def _pubsub_loop(self, settings: Settings) -> None:
        redis_client = get_async_pubsub_redis(settings)
        if redis_client is None:
            return
        backoff_seconds = 1.0
        while self._stop_event and not self._stop_event.is_set():
            pubsub = redis_client.pubsub()
            try:
                await pubsub.psubscribe(f"{_CHANNEL_PREFIX}*")
                backoff_seconds = 1.0
                while self._stop_event and not self._stop_event.is_set():
                    msg = await pubsub.get_message(
                        ignore_subscribe_messages=True,
                        timeout=5.0,
                    )
                    if not msg:
                        await asyncio.sleep(0.05)
                        continue
                    data_raw = msg.get("data")
                    if not isinstance(data_raw, str):
                        continue
                    envelope = json.loads(data_raw)
                    if envelope.get("origin") == _WORKER_ID:
                        continue
                    room = str(envelope.get("room", ""))
                    action = envelope.get("action")
                    if action == "broadcast":
                        await self._dispatch_local(
                            room=room,
                            payload=envelope.get("payload", {}),
                            sent_ts=envelope.get("sent_ts"),
                        )
                    elif action == "revoke":
                        only_uid = envelope.get("only_user_id")
                        await self._revoke_local(
                            room=room,
                            reason=str(envelope.get("reason", "Access revoked")),
                            event_type=str(envelope.get("event_type", "connection_revoked")),
                            only_user_id=uuid.UUID(only_uid) if only_uid else None,
                            close_code=int(envelope.get("close_code", 4409)),
                        )
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("Redis Pub/Sub listener reconnecting (%s)", type(exc).__name__)
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)
            finally:
                try:
                    await pubsub.aclose()
                except Exception:
                    pass

    async def register(
        self,
        *,
        room: str,
        websocket: WebSocket,
        user_id: uuid.UUID,
        max_connections_per_user: int = 10,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """Register WebSocket if within per-user connection cap."""
        uid_key = str(user_id)
        async with self._lock_for_loop():
            current = self._user_counts.get(uid_key, 0)
            if current >= max_connections_per_user:
                return False
            self._user_counts[uid_key] = current + 1
            bucket = self._rooms.setdefault(room, [])
            bucket.append(
                RoomConnection(
                    websocket=websocket,
                    user_id=user_id,
                    metadata=metadata or {},
                )
            )
        observability.record_ws_connect(1)
        return True

    async def unregister(self, *, room: str, websocket: WebSocket) -> None:
        removed_uid: str | None = None
        async with self._lock_for_loop():
            bucket = self._rooms.get(room)
            if not bucket:
                return
            remaining: list[RoomConnection] = []
            for entry in bucket:
                if entry.websocket is websocket:
                    removed_uid = str(entry.user_id)
                else:
                    remaining.append(entry)
            if remaining:
                self._rooms[room] = remaining
            else:
                self._rooms.pop(room, None)
            if removed_uid is not None:
                next_cnt = max(0, self._user_counts.get(removed_uid, 1) - 1)
                if next_cnt == 0:
                    self._user_counts.pop(removed_uid, None)
                else:
                    self._user_counts[removed_uid] = next_cnt
        if removed_uid is not None:
            observability.record_ws_connect(-1)

    async def _dispatch_local(
        self,
        *,
        room: str,
        payload: dict[str, Any],
        exclude_websocket: WebSocket | None = None,
        sent_ts: float | None = None,
    ) -> None:
        async with self._lock_for_loop():
            targets = list(self._rooms.get(room, []))
        dead: list[WebSocket] = []
        for entry in targets:
            if exclude_websocket is not None and entry.websocket is exclude_websocket:
                continue
            try:
                await entry.websocket.send_json(payload)
                delivery_ms = (
                    (time.perf_counter() - float(sent_ts)) * 1000.0
                    if sent_ts is not None
                    else None
                )
                observability.record_ws_message(delivery_ms)
            except Exception:
                dead.append(entry.websocket)
        for ws in dead:
            await self.unregister(room=room, websocket=ws)

    async def _revoke_local(
        self,
        *,
        room: str,
        reason: str,
        event_type: str,
        only_user_id: uuid.UUID | None = None,
        close_code: int = 4409,
    ) -> None:
        async with self._lock_for_loop():
            targets = list(self._rooms.get(room, []))
        for entry in targets:
            if only_user_id is not None and entry.user_id != only_user_id:
                continue
            try:
                await entry.websocket.send_json(
                    {
                        "type": event_type,
                        "reason": reason,
                    }
                )
                await entry.websocket.close(code=close_code, reason=reason[:120])
            except Exception:
                pass
            await self.unregister(room=room, websocket=entry.websocket)

    async def broadcast_room(
        self,
        *,
        room: str,
        payload: dict[str, Any],
        exclude_websocket: WebSocket | None = None,
        settings: Settings | None = None,
    ) -> None:
        """Dispatch locally AND publish via Redis Pub/Sub for other worker processes."""
        sent_ts = time.perf_counter()
        await self._dispatch_local(
            room=room,
            payload=payload,
            exclude_websocket=exclude_websocket,
            sent_ts=sent_ts,
        )
        await publish_pubsub_async(
            f"{_CHANNEL_PREFIX}{room}",
            {
                "origin": _WORKER_ID,
                "room": room,
                "action": "broadcast",
                "payload": payload,
                "sent_ts": time.time(),
            },
            settings=settings,
        )

    def broadcast_room_from_sync(
        self,
        *,
        room: str,
        payload: dict[str, Any],
        settings: Settings | None = None,
    ) -> None:
        """Broadcast from synchronous handlers across workers via loop + Redis Pub/Sub."""
        publish_pubsub_sync(
            f"{_CHANNEL_PREFIX}{room}",
            {
                "origin": _WORKER_ID,
                "room": room,
                "action": "broadcast",
                "payload": payload,
                "sent_ts": time.time(),
            },
            settings=settings,
        )
        self._schedule_from_sync(
            self._dispatch_local(room=room, payload=payload, sent_ts=time.perf_counter())
        )

    async def revoke_room(
        self,
        *,
        room: str,
        reason: str,
        event_type: str = "connection_revoked",
        only_user_id: uuid.UUID | None = None,
        close_code: int = 4409,
        settings: Settings | None = None,
    ) -> None:
        """Immediately revoke matching WebSockets locally and across Redis Pub/Sub workers."""
        await self._revoke_local(
            room=room,
            reason=reason,
            event_type=event_type,
            only_user_id=only_user_id,
            close_code=close_code,
        )
        await publish_pubsub_async(
            f"{_CHANNEL_PREFIX}{room}",
            {
                "origin": _WORKER_ID,
                "room": room,
                "action": "revoke",
                "reason": reason,
                "event_type": event_type,
                "only_user_id": str(only_user_id) if only_user_id else None,
                "close_code": close_code,
            },
            settings=settings,
        )

    def revoke_room_from_sync(
        self,
        *,
        room: str,
        reason: str,
        event_type: str = "connection_revoked",
        only_user_id: uuid.UUID | None = None,
        close_code: int = 4409,
        settings: Settings | None = None,
    ) -> None:
        publish_pubsub_sync(
            f"{_CHANNEL_PREFIX}{room}",
            {
                "origin": _WORKER_ID,
                "room": room,
                "action": "revoke",
                "reason": reason,
                "event_type": event_type,
                "only_user_id": str(only_user_id) if only_user_id else None,
                "close_code": close_code,
            },
            settings=settings,
        )
        self._schedule_from_sync(
            self._revoke_local(
                room=room,
                reason=reason,
                event_type=event_type,
                only_user_id=only_user_id,
                close_code=close_code,
            )
        )


realtime_broker = RedisRealtimeBroker()
