"""Automated tests for free OSM/Nominatim maps, privacy, and live WebSocket GPS tracking."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.core.enums import (
    DeliveryApprovalStatus,
    DeliveryLegStatus,
    HandoverType,
    UserRole,
)
from app.core.security import hash_password
from app.models import DeliveryJob, User, UserProfile, UserRoleAssignment
from app.modules.location.geocoding import clear_geocoding_cache


def _register_standard(client: TestClient, email: str, name: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "city": "Bengaluru",
        },
    )
    assert res.status_code == 201
    return res.json()


def _register_approved_partner(
    client: TestClient,
    *,
    db_session: Session,
    email: str,
    name: str,
) -> dict:
    admin_email = "admin_maps@example.com"
    if db_session.scalar(select(User).where(User.email == admin_email)) is None:
        admin = User(
            email=admin_email,
            password_hash=hash_password("AdminPass123!"),
            active_role=UserRole.ADMIN.value,
            is_verified=True,
            is_active=True,
        )
        db_session.add(admin)
        db_session.flush()
        db_session.add(UserProfile(user_id=admin.id, full_name="Maps Admin"))
        db_session.add(
            UserRoleAssignment(
                user_id=admin.id,
                role=UserRole.ADMIN.value,
                is_active=True,
            )
        )
        db_session.commit()
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": admin_email, "password": "AdminPass123!"},
    ).json()["tokens"]["access_token"]

    partner = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "account_type": "DELIVERY_PARTNER",
            "vehicle_type": "Two-Wheeler",
            "service_area": "Bengaluru",
        },
    ).json()
    assert (
        client.patch(
            f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
        ).status_code
        == 200
    )
    return partner


def _setup_delivery_job(
    client: TestClient,
    *,
    owner_token: str,
    renter_token: str,
) -> tuple[str, str]:
    item = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Cinema Drone Kit",
            "description": "4K drone kit with controller and spare battery pack.",
            "category": "Drones",
            "condition_summary": "Mint condition",
            "daily_rate_paise": 150000,
            "security_deposit_paise": 400000,
            "latitude": 12.9784,
            "longitude": 77.6408,
            "city": "Bengaluru",
            "neighborhood": "Indiranagar",
            "pickup_address": "Secret Apt 402, 12th Main Indiranagar, Bengaluru",
            "allows_self_pickup": True,
            "allows_delivery_pickup": True,
            "allows_self_return": True,
            "allows_delivery_return": False,
        },
    ).json()

    start = datetime.now(UTC) + timedelta(days=2)
    end = start + timedelta(days=2)
    neg = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "item_id": item["id"],
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "pickup_mode": "DELIVERY",
            "return_mode": "SELF",
            "delivery_address": "Koramangala 4th Block, Bengaluru",
            "delivery_latitude": 12.9352,
            "delivery_longitude": 77.6245,
        },
    ).json()
    conf = client.post(
        f"/api/v1/negotiations/{neg['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    rental_id = conf["rental"]["id"]
    job_id = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]
    return rental_id, job_id


def test_map_config_listing_privacy_and_nominatim_proxy(
    client: TestClient,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_geocoding_cache()
    cfg = client.get("/api/v1/location/config")
    assert cfg.status_code == 200
    cfg_data = cfg.json()
    assert cfg_data["map_tile_url"].startswith("https://")
    assert "OpenStreetMap" in cfg_data["map_attribution"]
    assert cfg_data["routing_provider"] == "haversine"

    owner = _register_standard(client, "map_owner@example.com", "Map Owner")
    owner_token = owner["tokens"]["access_token"]

    exact_lat, exact_lng = 12.978412, 77.640834
    secret_addr = "Flat 7B, Private Villa Street, Indiranagar"
    created = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Mirrorless Rental Kit",
            "description": "Camera body, lens, and waterproof pelican case.",
            "category": "Cameras",
            "condition_summary": "Mint",
            "daily_rate_paise": 120000,
            "security_deposit_paise": 300000,
            "latitude": exact_lat,
            "longitude": exact_lng,
            "city": "Bengaluru",
            "neighborhood": "Indiranagar",
            "pickup_address": secret_addr,
            "allows_self_pickup": True,
            "allows_self_return": True,
        },
    ).json()

    # Owner's private management response retains exact coordinates and pickup address.
    assert created["is_approximate_location"] is False
    assert created["pickup_address"] == secret_addr
    assert created["latitude"] == exact_lat
    assert created["longitude"] == exact_lng

    mine = client.get(
        "/api/v1/items/mine",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert mine[0]["pickup_address"] == secret_addr
    assert mine[0]["is_approximate_location"] is False

    # Public discovery & detail NEVER expose exact coordinates or street address!
    public_list = client.get("/api/v1/items", params={"city": "Bengaluru"}).json()["items"]
    assert len(public_list) == 1
    pub_item = public_list[0]
    assert pub_item["is_approximate_location"] is True
    assert pub_item["pickup_address"] is None
    assert (pub_item["latitude"], pub_item["longitude"]) != (exact_lat, exact_lng)

    pub_detail = client.get(f"/api/v1/items/{created['id']}").json()
    assert pub_detail["is_approximate_location"] is True
    assert pub_detail["pickup_address"] is None

    # Nominatim proxy: deliberate search, User-Agent, caching, rate limit, and failure fallback.
    calls: list[dict] = []

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict]:
            return [
                {
                    "display_name": "Indiranagar, Bengaluru, Karnataka, India",
                    "lat": "12.9784",
                    "lon": "77.6408",
                    "address": {"city": "Bengaluru", "suburb": "Indiranagar"},
                }
            ]

    def _fake_get(url: str, *, params: dict, headers: dict, timeout: float):
        calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        return _FakeResp()

    monkeypatch.setattr(httpx, "get", _fake_get)
    geo_1 = client.get(
        "/api/v1/location/geocode",
        headers={"Authorization": f"Bearer {owner_token}"},
        params={"q": "Indiranagar Metro", "city": "Bengaluru"},
    )
    assert geo_1.status_code == 200
    g1 = geo_1.json()
    assert g1["cached"] is False
    assert "OpenStreetMap" in g1["attribution"]
    assert g1["results"][0]["latitude"] == 12.9784
    assert len(calls) == 1
    assert "AnytimeMarketplace" in calls[0]["headers"]["User-Agent"]

    # Repeated query returns cached result without calling Nominatim again.
    geo_2 = client.get(
        "/api/v1/location/geocode",
        headers={"Authorization": f"Bearer {owner_token}"},
        params={"q": "Indiranagar Metro", "city": "Bengaluru"},
    )
    assert geo_2.status_code == 200
    assert geo_2.json()["cached"] is True
    assert len(calls) == 1

    # Query too short (<3 chars) rejected cleanly (no autocomplete abuse).
    assert (
        client.get(
            "/api/v1/location/geocode",
            headers={"Authorization": f"Bearer {owner_token}"},
            params={"q": "In"},
        ).status_code
        == 422
    )

    # Geocoding failure returns structured 503 for manual address fallback.
    clear_geocoding_cache()

    def _broken_get(*_args, **_kwargs):
        raise httpx.ConnectError("upstream down")

    monkeypatch.setattr(httpx, "get", _broken_get)
    fail_geo = client.get(
        "/api/v1/location/geocode",
        headers={"Authorization": f"Bearer {owner_token}"},
        params={"q": "MG Road Bengaluru"},
    )
    assert fail_geo.status_code == 503
    assert fail_geo.json()["code"] == "GEOCODING_UNAVAILABLE"

    # Approximate Haversine route estimate never claims road ETA.
    route_res = client.get(
        "/api/v1/location/route",
        headers={"Authorization": f"Bearer {owner_token}"},
        params={
            "origin_lat": 12.9784,
            "origin_lng": 77.6408,
            "dest_lat": 12.9352,
            "dest_lng": 77.6245,
        },
    )
    assert route_res.status_code == 200
    rdata = route_res.json()
    assert rdata["is_approximate"] is True
    assert rdata["eta_available"] is False
    assert rdata["distance_km"] > 4.0
    assert len(rdata["geometry"]) == 2
    _ = test_settings


def test_live_gps_websocket_auth_throttling_stale_and_revocation(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    owner = _register_standard(client, "trk_owner@example.com", "Track Owner")
    renter = _register_standard(client, "trk_renter@example.com", "Track Renter")
    outsider = _register_standard(client, "trk_outsider@example.com", "Track Outsider")
    partner = _register_approved_partner(
        client, db_session=db_session, email="trk_partner@example.com", name="Track Courier"
    )
    other_partner = _register_approved_partner(
        client, db_session=db_session, email="trk_other@example.com", name="Other Courier"
    )

    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]
    other_partner_token = other_partner["tokens"]["access_token"]

    rental_id, job_id = _setup_delivery_job(
        client, owner_token=owner_token, renter_token=renter_token
    )

    # Unauthenticated & unauthorized WebSocket connections are rejected.
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/location/ws/delivery-jobs/{job_id}"):
            pass
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/api/v1/location/ws/delivery-jobs/{job_id}?token={outsider_token}"
        ):
            pass

    # Unauthorized REST tracking access rejected (403).
    assert (
        client.get(
            f"/api/v1/location/delivery-jobs/{job_id}/tracking",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )

    # Tracking update rejected BEFORE partner accepts & becomes active.
    now_iso = datetime.now(UTC).isoformat()
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 12.97,
                "longitude": 77.60,
                "accuracy_meters": 12,
                "recorded_at": now_iso,
            },
        ).status_code
        == 403
    )

    # Partner accepts job -> still ACCEPTED (not active pickup/transit yet -> 409).
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 12.97,
                "longitude": 77.60,
                "accuracy_meters": 12,
                "recorded_at": now_iso,
            },
        ).status_code
        == 409
    )

    # Transition to PARTNER_TO_PICKUP -> tracking becomes active!
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 200
    )

    # Unassigned partner cannot push GPS (403).
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {other_partner_token}"},
            json={
                "latitude": 12.97,
                "longitude": 77.60,
                "accuracy_meters": 10,
                "recorded_at": now_iso,
            },
        ).status_code
        == 403
    )

    # Invalid future timestamp & out-of-range latitude rejected (422).
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 120.0,
                "longitude": 77.60,
                "accuracy_meters": 10,
                "recorded_at": now_iso,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 12.97,
                "longitude": 77.60,
                "accuracy_meters": 10,
                "recorded_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
            },
        ).status_code
        == 422
    )

    # Real-time WebSocket tracking: Renter subscribes while Partner streams GPS.
    with client.websocket_connect(
        f"/api/v1/location/ws/delivery-jobs/{job_id}?token={renter_token}"
    ) as sub_ws:
        init_frame = sub_ws.receive_json()
        assert init_frame["type"] == "tracking_snapshot"
        assert init_frame["tracking"]["tracking_allowed"] is True
        assert init_frame["tracking"]["partner_location"] is None

        with client.websocket_connect(
            f"/api/v1/location/ws/delivery-jobs/{job_id}?token={partner_token}"
        ) as pub_ws:
            pub_init = pub_ws.receive_json()
            assert pub_init["type"] == "tracking_snapshot"

            pub_ws.send_json(
                {
                    "type": "location_update",
                    "latitude": 12.975,
                    "longitude": 77.630,
                    "accuracy_meters": 14.0,
                    "recorded_at": datetime.now(UTC).isoformat(),
                }
            )
            ack = pub_ws.receive_json()
            assert ack["type"] == "location_ack"
            assert ack["throttled"] is False

            broadcast = sub_ws.receive_json()
            assert broadcast["type"] == "location_update"
            loc = broadcast["tracking"]["partner_location"]
            assert loc["latitude"] == 12.975
            assert loc["longitude"] == 77.630
            assert broadcast["tracking"]["is_stale"] is False

            # Immediate tiny jitter within min interval + min distance is throttled cleanly.
            pub_ws.send_json(
                {
                    "type": "location_update",
                    "latitude": 12.97501,
                    "longitude": 77.63001,
                    "accuracy_meters": 14.0,
                    "recorded_at": datetime.now(UTC).isoformat(),
                }
            )
            throttled_ack = pub_ws.receive_json()
            assert throttled_ack["type"] == "location_ack"
            assert throttled_ack["throttled"] is True

    # Verify stale location detection when received_at exceeds stale threshold.
    job_row = db_session.scalar(select(DeliveryJob).where(DeliveryJob.id == UUID(job_id)))
    assert job_row is not None
    job_row.last_location_received_at = datetime.now(UTC) - timedelta(
        seconds=test_settings.tracking_stale_after_seconds + 30
    )
    db_session.commit()

    stale_view = client.get(
        f"/api/v1/location/delivery-jobs/{job_id}/tracking",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert stale_view["is_stale"] is True
    assert stale_view["partner_location"] is not None

    # Complete full delivery handover -> tracking stops & coordinates are revoked/cleared!
    col_code = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
        },
    ).json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": col_code,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/in-transit",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 200
    )
    drop_code = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
        },
    ).json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
                "handover_code": drop_code,
            },
        ).status_code
        == 200
    )

    ended_view = client.get(
        f"/api/v1/location/delivery-jobs/{job_id}/tracking",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert ended_view["status"] == DeliveryLegStatus.DELIVERED.value
    assert ended_view["tracking_active"] is False
    assert ended_view["tracking_allowed"] is False
    assert ended_view["partner_location"] is None

    # Partner can no longer publish GPS updates after completion (403/409).
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 12.935,
                "longitude": 77.624,
                "accuracy_meters": 10,
                "recorded_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        in (403, 409)
    )


def test_tracking_terminates_on_cancellation_and_reassignment(
    client: TestClient,
    db_session: Session,
) -> None:
    owner = _register_standard(client, "term_owner@example.com", "Term Owner")
    renter = _register_standard(client, "term_renter@example.com", "Term Renter")
    partner = _register_approved_partner(
        client, db_session=db_session, email="term_partner@example.com", name="Term Courier"
    )
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]

    rental_id, job_id = _setup_delivery_job(
        client, owner_token=owner_token, renter_token=renter_token
    )
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert (
        client.post(
            f"/api/v1/location/delivery-jobs/{job_id}/location",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "latitude": 12.97,
                "longitude": 77.61,
                "accuracy_meters": 8.0,
                "recorded_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )

    # Partner releases/rejects job -> tracking stops & coords cleared immediately.
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/reject",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={"reason": "Vehicle flat tire before collection"},
        ).status_code
        == 200
    )
    after_reject = client.get(
        f"/api/v1/location/delivery-jobs/{job_id}/tracking",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert after_reject["tracking_active"] is False
    assert after_reject["partner_location"] is None

    # Re-accept & start pickup, then cancel rental -> tracking stops & coords cleared.
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/location/delivery-jobs/{job_id}/location",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "latitude": 12.971,
            "longitude": 77.611,
            "accuracy_meters": 8.0,
            "recorded_at": datetime.now(UTC).isoformat(),
        },
    )
    assert (
        client.post(
            f"/api/v1/rentals/{rental_id}/cancel",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"reason": "Plans changed"},
        ).status_code
        == 200
    )
    after_cancel = client.get(
        f"/api/v1/location/delivery-jobs/{job_id}/tracking",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert after_cancel["status"] == DeliveryLegStatus.CANCELLED.value
    assert after_cancel["tracking_active"] is False
    assert after_cancel["partner_location"] is None
