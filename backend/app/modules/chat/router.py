from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, require_roles
from app.core.enums import UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.modules.chat.service import (
    _resolve_chat_actor,
    get_job_conversation,
    list_my_conversations,
    mark_chat_read,
    register_chat_websocket,
    report_chat_abuse,
    send_chat_message,
    serialize_conversation,
    unregister_chat_websocket,
)
from app.modules.location.tracking_service import authenticate_websocket_user
from app.schemas import (
    ChatMessageOut,
    ChatMessageSendRequest,
    ChatReportCreateRequest,
    ChatReportOut,
    DeliveryConversationOut,
)
from app.services.redis_service import set_presence

router = APIRouter(prefix="/chat", tags=["chat"])

_CHAT_ROLES = require_roles(UserRole.OWNER, UserRole.RENTER, UserRole.DELIVERY_PARTNER)


@router.get("/conversations", response_model=list[DeliveryConversationOut])
def get_my_chat_conversations(
    auth_ctx: Annotated[AuthContext, Depends(_CHAT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DeliveryConversationOut]:
    """List delivery-job-scoped conversations where caller is Owner, Renter, or Partner."""
    return list_my_conversations(db, auth_ctx=auth_ctx)


@router.get("/jobs/{job_id}", response_model=DeliveryConversationOut)
def get_delivery_job_chat(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_CHAT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryConversationOut:
    """Open or retrieve conversation history for a delivery job."""
    return get_job_conversation(db, job_id=job_id, user_id=auth_ctx.user.id)


@router.post(
    "/jobs/{job_id}/messages",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
def post_delivery_chat_message(
    job_id: UUID,
    payload: ChatMessageSendRequest,
    auth_ctx: Annotated[AuthContext, Depends(_CHAT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatMessageOut:
    """Send a sanitized text or quick-reply message inside a delivery job conversation."""
    return send_chat_message(
        db,
        job_id=job_id,
        sender_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )


@router.post("/jobs/{job_id}/read")
def post_mark_delivery_chat_read(
    job_id: UUID,
    auth_ctx: Annotated[AuthContext, Depends(_CHAT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    """Update read cursor and emit read receipt if user enabled read receipts."""
    return mark_chat_read(
        db,
        job_id=job_id,
        user_id=auth_ctx.user.id,
        settings=settings,
    )


@router.post(
    "/jobs/{job_id}/report",
    response_model=ChatReportOut,
    status_code=status.HTTP_201_CREATED,
)
def post_report_delivery_chat(
    job_id: UUID,
    payload: ChatReportCreateRequest,
    auth_ctx: Annotated[AuthContext, Depends(_CHAT_ROLES)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatReportOut:
    """Report inappropriate chat behavior and optionally block further chat messages."""
    return report_chat_abuse(
        db,
        job_id=job_id,
        user_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )


def _resolve_ws_settings(websocket: WebSocket) -> Settings:
    provider = websocket.app.dependency_overrides.get(get_settings, get_settings)
    return provider()


@contextmanager
def _open_ws_db_session(websocket: WebSocket):
    db_gen_fn = websocket.app.dependency_overrides.get(get_db, get_db)
    gen = db_gen_fn()
    db = next(gen)
    try:
        yield db
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


@router.websocket("/ws/jobs/{job_id}")
async def ws_delivery_job_chat(
    websocket: WebSocket,
    job_id: UUID,
    token: str | None = None,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Authenticated multi-worker WebSocket for delivery-job-scoped in-app chat."""
    settings = _resolve_ws_settings(websocket)
    raw_token = token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()

    user_id: UUID | None = None
    actor_role: str | None = None
    snapshot: DeliveryConversationOut | None = None
    with _open_ws_db_session(websocket) as db:
        try:
            user, _roles = authenticate_websocket_user(db, token=raw_token, settings=settings)
            job, conv, actor_role = _resolve_chat_actor(
                db, job_id=job_id, user_id=user.id
            )
            user_id = user.id
            snapshot = serialize_conversation(
                db,
                job=job,
                conv=conv,
                actor_id=user.id,
                actor_role=actor_role,
            )
        except AnytimeError as exc:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason=exc.message[:120],
            )
            return

    assert user_id is not None and actor_role is not None and snapshot is not None
    await websocket.accept()
    registered = await register_chat_websocket(
        job_id=job_id,
        user_id=user_id,
        actor_role=actor_role,
        websocket=websocket,
        settings=settings,
    )
    if not registered:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="WebSocket connection cap exceeded.",
        )
        return

    await websocket.send_json(
        {"type": "chat_snapshot", "conversation": snapshot.model_dump(mode="json")}
    )

    try:
        while True:
            raw_text = await websocket.receive_text()
            if len(raw_text.encode("utf-8")) > settings.ws_max_payload_bytes:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "PAYLOAD_TOO_LARGE",
                        "message": "WebSocket frame exceeds allowed byte limit.",
                    }
                )
                continue
            try:
                import json

                incoming = json.loads(raw_text)
            except Exception:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "INVALID_JSON",
                        "message": "Invalid JSON message frame.",
                    }
                )
                continue

            if not isinstance(incoming, dict):
                continue
            msg_type = incoming.get("type")
            if msg_type == "ping":
                set_presence(
                    namespace="chat",
                    entity_id=str(job_id),
                    user_id=str(user_id),
                    online=True,
                    ttl_seconds=120,
                    settings=settings,
                )
                await websocket.send_json({"type": "pong"})
                continue

            if msg_type == "send_message":
                with _open_ws_db_session(websocket) as session_db:
                    try:
                        # Revalidate user & session & authorization on message send
                        authenticate_websocket_user(
                            session_db, token=raw_token, settings=settings
                        )
                        req = ChatMessageSendRequest.model_validate(incoming)
                        sent = send_chat_message(
                            session_db,
                            job_id=job_id,
                            sender_id=user_id,
                            payload=req,
                            settings=settings,
                        )
                        await websocket.send_json(
                            {"type": "message_ack", "message": sent.model_dump(mode="json")}
                        )
                    except AnytimeError as exc:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": exc.code,
                                "message": exc.message,
                            }
                        )
                        if exc.status_code in (401, 403):
                            await websocket.close(
                                code=status.WS_1008_POLICY_VIOLATION,
                                reason=exc.message[:120],
                            )
                            break
                    except Exception:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": "VALIDATION_ERROR",
                                "message": "Invalid chat message payload.",
                            }
                        )
            elif msg_type == "mark_read":
                with _open_ws_db_session(websocket) as session_db:
                    try:
                        mark_chat_read(
                            session_db,
                            job_id=job_id,
                            user_id=user_id,
                            settings=settings,
                        )
                    except AnytimeError:
                        pass
    except WebSocketDisconnect:
        pass
    finally:
        await unregister_chat_websocket(
            job_id=job_id,
            user_id=user_id,
            websocket=websocket,
            settings=settings,
        )
