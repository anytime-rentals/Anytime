from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Header,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import AuthContext, get_current_auth_context, require_roles
from app.core.enums import UserRole
from app.core.exceptions import AnytimeError
from app.database import get_db
from app.modules.location.geocoding import (
    GeocodingProviderProtocol,
    get_geocoding_provider,
)
from app.modules.location.routing import get_routing_provider
from app.modules.location.tracking_service import (
    _load_tracking_job,
    authenticate_websocket_user,
    get_tracking_state,
    record_partner_location,
    resolve_job_viewer_role,
    serialize_tracking_state,
    tracking_ws_manager,
)
from app.schemas import (
    DeliveryTrackingOut,
    GeocodeResponseOut,
    MapRuntimeConfigOut,
    PartnerLocationUpdateRequest,
    RouteEstimateOut,
)

router = APIRouter(prefix="/location", tags=["location"])


def get_geocoding_dep(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GeocodingProviderProtocol:
    """Dependency providing deliberate OSM/Nominatim geocoding proxy."""
    return get_geocoding_provider(settings)


@router.get("/config", response_model=MapRuntimeConfigOut)
def get_map_config(
    settings: Annotated[Settings, Depends(get_settings)],
) -> MapRuntimeConfigOut:
    """Expose configurable tile URL, attribution, and tracking cadence settings."""
    return MapRuntimeConfigOut(
        map_tile_url=settings.map_tile_url,
        map_attribution=settings.map_attribution,
        geocoding_provider=settings.geocoding_provider,
        geocoding_enabled=settings.geocoding_provider.lower() != "disabled",
        routing_provider=settings.routing_provider,
        tracking_stale_after_seconds=settings.tracking_stale_after_seconds,
        tracking_min_interval_seconds=settings.tracking_min_interval_seconds,
        tracking_min_distance_meters=settings.tracking_min_distance_meters,
    )


@router.get("/geocode", response_model=GeocodeResponseOut)
def get_geocode_search(
    q: Annotated[str, Query(min_length=3, max_length=200)],
    _auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    geocoder: Annotated[GeocodingProviderProtocol, Depends(get_geocoding_dep)],
    city: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=5)] = 5,
) -> GeocodeResponseOut:
    """Deliberate user-triggered address search proxied through Nominatim (1 req/sec)."""
    return geocoder.search(query=q, city=city, limit=limit)


@router.get("/route", response_model=RouteEstimateOut)
def get_route_estimate(
    origin_lat: Annotated[float, Query(ge=-90.0, le=90.0)],
    origin_lng: Annotated[float, Query(ge=-180.0, le=180.0)],
    dest_lat: Annotated[float, Query(ge=-90.0, le=90.0)],
    dest_lng: Annotated[float, Query(ge=-180.0, le=180.0)],
    _auth_ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RouteEstimateOut:
    """Return approximate straight-line Haversine route estimate without road ETA claims."""
    return get_routing_provider(settings).estimate_route(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
    )


@router.get("/delivery-jobs/{job_id}/tracking", response_model=DeliveryTrackingOut)
def get_delivery_job_tracking(
    job_id: UUID,
    auth_ctx: Annotated[
        AuthContext,
        Depends(
            require_roles(
                UserRole.OWNER,
                UserRole.RENTER,
                UserRole.DELIVERY_PARTNER,
                UserRole.ADMIN,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryTrackingOut:
    """Authorized tracking snapshot for Owner, Renter, assigned Partner, or Admin."""
    return get_tracking_state(
        db,
        job_id=job_id,
        viewer_id=auth_ctx.user.id,
        is_admin=UserRole.ADMIN in auth_ctx.roles,
        settings=settings,
    )


@router.post("/delivery-jobs/{job_id}/location", response_model=DeliveryTrackingOut)
async def post_delivery_job_location(
    job_id: UUID,
    payload: PartnerLocationUpdateRequest,
    auth_ctx: Annotated[AuthContext, Depends(require_roles(UserRole.DELIVERY_PARTNER))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeliveryTrackingOut:
    """Assigned active delivery partner pushes GPS location and notifies subscribers."""
    result = record_partner_location(
        db,
        job_id=job_id,
        partner_id=auth_ctx.user.id,
        payload=payload,
        settings=settings,
    )
    if not result.throttled:
        participant_view = get_tracking_state(
            db,
            job_id=job_id,
            viewer_id=auth_ctx.user.id,
            is_admin=True,
            settings=settings,
        )
        participant_view.viewer_role = "PARTICIPANT"
        await tracking_ws_manager.broadcast_json(
            job_id=job_id,
            message={
                "type": "location_update",
                "tracking": participant_view.model_dump(mode="json"),
            },
        )
    return result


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


@router.websocket("/ws/delivery-jobs/{job_id}")
async def ws_delivery_job_tracking(
    websocket: WebSocket,
    job_id: UUID,
    token: str | None = None,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Authenticated WebSocket channel for live partner GPS updates and tracking."""
    settings = _resolve_ws_settings(websocket)
    raw_token = token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()

    viewer_id: UUID | None = None
    viewer_role: str | None = None
    with _open_ws_db_session(websocket) as db:
        try:
            user, roles = authenticate_websocket_user(db, token=raw_token, settings=settings)
            job = _load_tracking_job(db, job_id=job_id)
            viewer_role = resolve_job_viewer_role(
                job,
                user_id=user.id,
                is_admin=UserRole.ADMIN in roles,
            )
            viewer_id = user.id
            snapshot = serialize_tracking_state(
                job,
                viewer_role=viewer_role,
                settings=settings,
            )
        except AnytimeError as exc:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason=exc.message[:120],
            )
            return

    await websocket.accept()
    assert viewer_id is not None and viewer_role is not None
    try:
        await tracking_ws_manager.register(
            job_id=job_id,
            websocket=websocket,
            user_id=viewer_id,
            role=viewer_role,
        )
    except AnytimeError as exc:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason=exc.message[:120],
        )
        return
    await websocket.send_json(
        {
            "type": "tracking_snapshot",
            "tracking": snapshot.model_dump(mode="json"),
        }
    )

    try:
        while True:
            incoming = await websocket.receive_json()
            msg_type = incoming.get("type") if isinstance(incoming, dict) else None
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if msg_type == "location_update":
                if viewer_role != "PARTNER":
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "FORBIDDEN",
                            "message": "Only the assigned partner may publish GPS updates.",
                        }
                    )
                    continue

                with _open_ws_db_session(websocket) as session_db:
                    try:
                        loc_req = PartnerLocationUpdateRequest.model_validate(incoming)
                        result = record_partner_location(
                            session_db,
                            job_id=job_id,
                            partner_id=viewer_id,
                            payload=loc_req,
                            settings=settings,
                        )
                        await websocket.send_json(
                            {
                                "type": "location_ack",
                                "throttled": result.throttled,
                                "tracking": result.model_dump(mode="json"),
                            }
                        )
                        if not result.throttled:
                            participant_view = get_tracking_state(
                                session_db,
                                job_id=job_id,
                                viewer_id=viewer_id,
                                is_admin=True,
                                settings=settings,
                            )
                            participant_view.viewer_role = "PARTICIPANT"
                            await tracking_ws_manager.broadcast_json(
                                job_id=job_id,
                                message={
                                    "type": "location_update",
                                    "tracking": participant_view.model_dump(mode="json"),
                                },
                                exclude_websocket=websocket,
                            )
                    except ValidationError as exc:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": "INVALID_COORDINATES",
                                "message": str(
                                    exc.errors()[0].get("msg", "Invalid GPS payload")
                                ),
                            }
                        )
                    except AnytimeError as exc:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": exc.code,
                                "message": exc.message,
                            }
                        )
                        if exc.code in ("FORBIDDEN", "TRACKING_INACTIVE"):
                            await websocket.close(
                                code=status.WS_1008_POLICY_VIOLATION,
                                reason=exc.message[:120],
                            )
                            break
    except WebSocketDisconnect:
        pass
    finally:
        await tracking_ws_manager.unregister(job_id=job_id, websocket=websocket)
