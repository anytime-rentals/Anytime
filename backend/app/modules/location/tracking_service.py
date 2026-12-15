import asyncio
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.deps import ensure_utc
from app.core.enums import DeliveryLegStatus, UserRole
from app.core.exceptions import AnytimeError
from app.core.security import decode_access_token
from app.models import AuthSession, DeliveryJob, User
from app.modules.delivery.eligibility_service import assert_partner_eligible
from app.modules.listings.service import haversine_km
from app.modules.location.routing import get_routing_provider
from app.schemas import (
    DeliveryTrackingOut,
    PartnerLocationOut,
    PartnerLocationUpdateRequest,
    RoutePointOut,
)

# Live GPS tracking is strictly scoped to active assigned delivery legs.
ACTIVE_TRACKING_STATUSES: set[str] = {
    DeliveryLegStatus.PARTNER_TO_PICKUP.value,
    DeliveryLegStatus.ITEM_COLLECTED.value,
    DeliveryLegStatus.IN_TRANSIT.value,
}


@dataclass
class _WSClientEntry:
    websocket: WebSocket
    user_id: UUID
    role: Literal["PARTICIPANT", "PARTNER", "ADMIN"]


class TrackingConnectionManager:
    """In-memory WebSocket connection registry per delivery job ID."""

    def __init__(self) -> None:
        self._connections: dict[str, list[_WSClientEntry]] = {}
        self._lock = asyncio.Lock()

    async def register(
        self,
        *,
        job_id: UUID,
        websocket: WebSocket,
        user_id: UUID,
        role: Literal["PARTICIPANT", "PARTNER", "ADMIN"],
    ) -> None:
        key = str(job_id)
        async with self._lock:
            bucket = self._connections.setdefault(key, [])
            bucket.append(
                _WSClientEntry(websocket=websocket, user_id=user_id, role=role)
            )

    async def unregister(self, *, job_id: UUID, websocket: WebSocket) -> None:
        key = str(job_id)
        async with self._lock:
            bucket = self._connections.get(key)
            if not bucket:
                return
            remaining = [entry for entry in bucket if entry.websocket is not websocket]
            if remaining:
                self._connections[key] = remaining
            else:
                self._connections.pop(key, None)

    async def broadcast_json(
        self,
        *,
        job_id: UUID,
        message: dict,
        exclude_websocket: WebSocket | None = None,
    ) -> None:
        key = str(job_id)
        async with self._lock:
            targets = list(self._connections.get(key, []))
        dead: list[WebSocket] = []
        for entry in targets:
            if exclude_websocket is not None and entry.websocket is exclude_websocket:
                continue
            try:
                await entry.websocket.send_json(message)
            except Exception:
                dead.append(entry.websocket)
        for ws in dead:
            await self.unregister(job_id=job_id, websocket=ws)

    async def revoke_job_connections(
        self,
        *,
        job_id: UUID,
        reason: str,
        only_partner_id: UUID | None = None,
    ) -> None:
        """Close subscribed or partner WebSockets immediately on stop/reassignment."""
        key = str(job_id)
        async with self._lock:
            targets = list(self._connections.get(key, []))
        for entry in targets:
            if only_partner_id is not None and entry.user_id != only_partner_id:
                continue
            try:
                await entry.websocket.send_json(
                    {
                        "type": "tracking_stopped",
                        "job_id": str(job_id),
                        "reason": reason,
                    }
                )
                await entry.websocket.close(code=4409, reason=reason[:120])
            except Exception:
                pass
            await self.unregister(job_id=job_id, websocket=entry.websocket)


tracking_ws_manager = TrackingConnectionManager()


def schedule_tracking_revocation(
    *,
    job_id: UUID,
    reason: str,
    only_partner_id: UUID | None = None,
) -> None:
    """Safely notify/close live WebSockets from synchronous service handlers."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(
        tracking_ws_manager.revoke_job_connections(
            job_id=job_id,
            reason=reason,
            only_partner_id=only_partner_id,
        )
    )


def _load_tracking_job(
    db: Session,
    *,
    job_id: UUID,
    for_update: bool = False,
) -> DeliveryJob:
    stmt = (
        select(DeliveryJob)
        .options(selectinload(DeliveryJob.rental))
        .where(DeliveryJob.id == job_id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    job = db.scalar(stmt)
    if job is None:
        raise AnytimeError(
            code="JOB_NOT_FOUND",
            message="Delivery job was not found.",
            status_code=404,
        )
    return job


def resolve_job_viewer_role(
    job: DeliveryJob,
    *,
    user_id: UUID,
    is_admin: bool,
) -> Literal["PARTICIPANT", "PARTNER", "ADMIN"]:
    if is_admin:
        return "ADMIN"
    if job.assigned_partner_id == user_id and job.status in ACTIVE_TRACKING_STATUSES | {
        DeliveryLegStatus.ACCEPTED.value
    }:
        return "PARTNER"
    if job.rental is not None and user_id in (job.rental.owner_id, job.rental.renter_id):
        return "PARTICIPANT"
    raise AnytimeError(
        code="FORBIDDEN",
        message="You are not authorized to access location tracking for this delivery job.",
        status_code=403,
    )


def authenticate_websocket_user(
    db: Session,
    *,
    token: str | None,
    settings: Settings,
) -> tuple[User, set[UserRole]]:
    """Validate JWT & active AuthSession before accepting a WebSocket connection."""
    if not token:
        raise AnytimeError(
            code="UNAUTHORIZED",
            message="Authentication token is required for live tracking.",
            status_code=401,
        )
    payload = decode_access_token(token, settings)
    try:
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except (KeyError, ValueError) as exc:
        raise AnytimeError(
            code="INVALID_TOKEN",
            message="Malformed token claims.",
            status_code=401,
        ) from exc

    now = datetime.now(UTC)
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.id == session_id,
            AuthSession.user_id == user_id,
        )
    )
    if (
        session is None
        or session.revoked_at is not None
        or ensure_utc(session.expires_at) <= now
    ):
        raise AnytimeError(
            code="SESSION_INVALID",
            message="Authentication session is expired or revoked.",
            status_code=401,
        )

    user = db.scalar(
        select(User)
        .options(selectinload(User.role_assignments), selectinload(User.delivery_partner_profile))
        .where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise AnytimeError(
            code="ACCOUNT_INACTIVE",
            message="User account is inactive.",
            status_code=401,
        )
    roles = {
        UserRole(ra.role) for ra in user.role_assignments if ra.is_active
    }
    return user, roles


def serialize_tracking_state(
    job: DeliveryJob,
    *,
    viewer_role: Literal["PARTICIPANT", "PARTNER", "ADMIN"],
    settings: Settings,
    throttled: bool = False,
) -> DeliveryTrackingOut:
    """Serialize live or stale delivery tracking view strictly honoring privacy rules."""
    now = datetime.now(UTC)
    tracking_allowed = (
        job.status in ACTIVE_TRACKING_STATUSES and job.assigned_partner_id is not None
    )

    origin: RoutePointOut | None = None
    if job.origin_latitude is not None and job.origin_longitude is not None:
        origin = RoutePointOut(
            latitude=job.origin_latitude,
            longitude=job.origin_longitude,
            label=job.origin_address if tracking_allowed or viewer_role != "PARTNER" else job.city,
        )

    destination: RoutePointOut | None = None
    if job.destination_latitude is not None and job.destination_longitude is not None:
        destination = RoutePointOut(
            latitude=job.destination_latitude,
            longitude=job.destination_longitude,
            label=(
                job.destination_address
                if tracking_allowed or viewer_role != "PARTNER"
                else job.city
            ),
        )

    route_estimate = None
    if origin is not None and destination is not None:
        route_estimate = get_routing_provider(settings).estimate_route(
            origin_lat=origin.latitude,
            origin_lng=origin.longitude,
            dest_lat=destination.latitude,
            dest_lng=destination.longitude,
        )

    # Revoke live partner coordinates whenever tracking is ended / non-active!
    partner_location: PartnerLocationOut | None = None
    is_stale = False
    if (
        tracking_allowed
        and job.last_partner_latitude is not None
        and job.last_partner_longitude is not None
        and job.last_location_recorded_at is not None
        and job.last_location_received_at is not None
    ):
        received_at = ensure_utc(job.last_location_received_at)
        age_seconds = (now - received_at).total_seconds()
        is_stale = age_seconds > settings.tracking_stale_after_seconds
        partner_location = PartnerLocationOut(
            latitude=job.last_partner_latitude,
            longitude=job.last_partner_longitude,
            accuracy_meters=job.last_location_accuracy_meters,
            recorded_at=ensure_utc(job.last_location_recorded_at),
            received_at=received_at,
        )

    return DeliveryTrackingOut(
        job_id=job.id,
        job_code=job.job_code,
        rental_id=job.rental_id,
        rental_code=job.rental_code,
        leg_type=job.leg_type,  # type: ignore[arg-type]
        status=job.status,  # type: ignore[arg-type]
        tracking_active=bool(job.tracking_active and tracking_allowed),
        tracking_allowed=tracking_allowed,
        is_stale=is_stale,
        stale_after_seconds=settings.tracking_stale_after_seconds,
        throttled=throttled,
        stopped_at=ensure_utc(job.tracking_stopped_at) if job.tracking_stopped_at else None,
        origin=origin,
        destination=destination,
        partner_location=partner_location,
        route_estimate=route_estimate,
        viewer_role=viewer_role,
        map_attribution=settings.map_attribution,
    )


def get_tracking_state(
    db: Session,
    *,
    job_id: UUID,
    viewer_id: UUID,
    is_admin: bool,
    settings: Settings,
) -> DeliveryTrackingOut:
    """Return authorized tracking snapshot for a delivery job."""
    job = _load_tracking_job(db, job_id=job_id)
    viewer_role = resolve_job_viewer_role(job, user_id=viewer_id, is_admin=is_admin)
    return serialize_tracking_state(job, viewer_role=viewer_role, settings=settings)


def record_partner_location(
    db: Session,
    *,
    job_id: UUID,
    partner_id: UUID,
    payload: PartnerLocationUpdateRequest,
    settings: Settings,
) -> DeliveryTrackingOut:
    """Validate assignment, coords, timestamp, and persist active partner GPS location."""
    if not (math.isfinite(payload.latitude) and math.isfinite(payload.longitude)):
        raise AnytimeError(
            code="INVALID_COORDINATES",
            message="Latitude and longitude must be finite numbers.",
            status_code=422,
        )
    if payload.accuracy_meters is not None and not math.isfinite(payload.accuracy_meters):
        raise AnytimeError(
            code="INVALID_COORDINATES",
            message="Location accuracy must be finite.",
            status_code=422,
        )

    now = datetime.now(UTC)
    recorded_at = ensure_utc(payload.recorded_at)
    if recorded_at > now + timedelta(seconds=60) or recorded_at < now - timedelta(minutes=10):
        raise AnytimeError(
            code="INVALID_TIMESTAMP",
            message="GPS recorded_at timestamp is outside the valid live window.",
            status_code=422,
        )

    assert_partner_eligible(db, partner_user_id=partner_id, require_available=False)
    job = _load_tracking_job(db, job_id=job_id, for_update=True)
    if job.assigned_partner_id != partner_id:
        raise AnytimeError(
            code="FORBIDDEN",
            message="Only the currently assigned delivery partner can publish location.",
            status_code=403,
        )
    if job.status not in ACTIVE_TRACKING_STATUSES:
        raise AnytimeError(
            code="TRACKING_INACTIVE",
            message=(
                f"Live GPS tracking is only active during pickup/transit "
                f"(current status: {job.status})."
            ),
            status_code=409,
        )

    # Apply sensible server-side interval & movement threshold throttling.
    if (
        job.last_partner_latitude is not None
        and job.last_partner_longitude is not None
        and job.last_location_received_at is not None
    ):
        elapsed = (now - ensure_utc(job.last_location_received_at)).total_seconds()
        moved_meters = (
            haversine_km(
                job.last_partner_latitude,
                job.last_partner_longitude,
                payload.latitude,
                payload.longitude,
            )
            * 1000.0
        )
        if (
            elapsed < settings.tracking_min_interval_seconds
            and moved_meters < settings.tracking_min_distance_meters
        ):
            return serialize_tracking_state(
                job,
                viewer_role="PARTNER",
                settings=settings,
                throttled=True,
            )

    job.last_partner_latitude = payload.latitude
    job.last_partner_longitude = payload.longitude
    job.last_location_accuracy_meters = payload.accuracy_meters
    job.last_location_recorded_at = recorded_at
    job.last_location_received_at = now
    job.tracking_active = True
    job.tracking_stopped_at = None
    db.commit()
    db.refresh(job)
    return serialize_tracking_state(job, viewer_role="PARTNER", settings=settings)


def stop_job_tracking_in_tx(
    job: DeliveryJob,
    *,
    now: datetime,
    reason: str,
    clear_coordinates: bool = True,
    revoked_partner_id: UUID | None = None,
) -> None:
    """Stop tracking and clear sensitive coordinates inside an active DB transaction."""
    was_active = job.tracking_active or job.last_partner_latitude is not None
    job.tracking_active = False
    job.tracking_stopped_at = now
    if clear_coordinates:
        job.last_partner_latitude = None
        job.last_partner_longitude = None
        job.last_location_accuracy_meters = None
        job.last_location_recorded_at = None
        job.last_location_received_at = None
    if was_active or revoked_partner_id is not None:
        schedule_tracking_revocation(
            job_id=job.id,
            reason=reason,
            only_partner_id=revoked_partner_id,
        )
