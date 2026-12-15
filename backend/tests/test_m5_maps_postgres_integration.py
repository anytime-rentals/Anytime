"""Live PostgreSQL 16 integration tests for free maps & WebSocket GPS tracking."""

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.config import get_settings
from app.core.enums import DeliveryApprovalStatus, DeliveryLegStatus, UserRole
from app.core.security import hash_password
from app.database import get_session_factory
from app.main import create_app
from app.models import (
    AdminAuditLog,
    DeliveryJob,
    Item,
    Rental,
    RentalNegotiation,
    User,
    UserProfile,
    UserRoleAssignment,
)

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to run live PostgreSQL 16 integration tests.",
)


def _pg_client() -> TestClient:
    get_settings.cache_clear()
    return TestClient(create_app(get_settings()))


def test_postgres_maps_privacy_and_websocket_tracking_lifecycle() -> None:
    with _pg_client() as client:
        tag = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        owner_email = f"pg_maps_owner_{tag}@example.com"
        renter_email = f"pg_maps_renter_{tag}@example.com"
        partner_email = f"pg_maps_partner_{tag}@example.com"
        admin_email = f"pg_maps_admin_{tag}@example.com"

        session = get_session_factory()()
        try:
            admin = User(
                email=admin_email,
                password_hash=hash_password("AdminPass123!"),
                active_role=UserRole.ADMIN.value,
                is_verified=True,
                is_active=True,
            )
            session.add(admin)
            session.flush()
            session.add(UserProfile(user_id=admin.id, full_name="PG Maps Admin"))
            session.add(
                UserRoleAssignment(
                    user_id=admin.id, role=UserRole.ADMIN.value, is_active=True
                )
            )
            session.commit()
        finally:
            session.close()

        admin_token = client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": "AdminPass123!"},
        ).json()["tokens"]["access_token"]

        owner = client.post(
            "/api/v1/auth/register",
            json={
                "email": owner_email,
                "password": "StrongPass123!",
                "full_name": "PG Maps Owner",
                "city": "Bengaluru",
            },
        ).json()
        renter = client.post(
            "/api/v1/auth/register",
            json={
                "email": renter_email,
                "password": "StrongPass123!",
                "full_name": "PG Maps Renter",
                "city": "Bengaluru",
            },
        ).json()
        partner = client.post(
            "/api/v1/auth/register",
            json={
                "email": partner_email,
                "password": "StrongPass123!",
                "full_name": "PG Maps Courier",
                "account_type": "DELIVERY_PARTNER",
                "vehicle_type": "Scooter",
                "service_area": "Bengaluru",
            },
        ).json()
        client.patch(
            f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
        )

        owner_token = owner["tokens"]["access_token"]
        renter_token = renter["tokens"]["access_token"]
        partner_token = partner["tokens"]["access_token"]

        item = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "title": f"PG Map Tripod {tag}",
                "description": "Heavy-duty fluid video tripod for Bengaluru live tracking test.",
                "category": "Cameras",
                "condition_summary": "Excellent",
                "daily_rate_paise": 70000,
                "security_deposit_paise": 200000,
                "latitude": 12.9716,
                "longitude": 77.5946,
                "city": "Bengaluru",
                "neighborhood": "MG Road",
                "pickup_address": "Confidential Studio 12B, Church St",
                "allows_self_pickup": True,
                "allows_delivery_pickup": True,
                "allows_self_return": True,
                "allows_delivery_return": False,
            },
        ).json()
        item_id = item["id"]

        pub = client.get(f"/api/v1/items/{item_id}").json()
        assert pub["is_approximate_location"] is True
        assert pub["pickup_address"] is None

        start = datetime.now(UTC) + timedelta(days=4)
        end = start + timedelta(days=2)
        neg = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "item_id": item_id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "pickup_mode": "DELIVERY",
                "return_mode": "SELF",
                "delivery_address": "HSR Sector 2, Bengaluru",
                "delivery_latitude": 12.9121,
                "delivery_longitude": 77.6446,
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

        client.post(
            f"/api/v1/delivery/jobs/{job_id}/accept",
            headers={"Authorization": f"Bearer {partner_token}"},
        )
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
            headers={"Authorization": f"Bearer {partner_token}"},
        )

        with client.websocket_connect(
            f"/api/v1/location/ws/delivery-jobs/{job_id}?token={renter_token}"
        ) as sub_ws:
            _ = sub_ws.receive_json()
            with client.websocket_connect(
                f"/api/v1/location/ws/delivery-jobs/{job_id}?token={partner_token}"
            ) as pub_ws:
                _ = pub_ws.receive_json()
                pub_ws.send_json(
                    {
                        "type": "location_update",
                        "latitude": 12.9501,
                        "longitude": 77.6122,
                        "accuracy_meters": 9.5,
                        "recorded_at": datetime.now(UTC).isoformat(),
                    }
                )
                assert pub_ws.receive_json()["throttled"] is False
                update = sub_ws.receive_json()
                assert update["tracking"]["partner_location"]["latitude"] == 12.9501
                assert update["tracking"]["route_estimate"]["is_approximate"] is True

        # Cancel rental -> verify tracking revoked in PostgreSQL 16.
        assert (
            client.post(
                f"/api/v1/rentals/{rental_id}/cancel",
                headers={"Authorization": f"Bearer {renter_token}"},
                json={"reason": "PG cleanup cancel"},
            ).status_code
            == 200
        )
        ended = client.get(
            f"/api/v1/location/delivery-jobs/{job_id}/tracking",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()
        assert ended["status"] == DeliveryLegStatus.CANCELLED.value
        assert ended["tracking_active"] is False
        assert ended["partner_location"] is None

        # Cleanup synthetic test rows without disturbing demo records.
        session = get_session_factory()()
        try:
            session.execute(
                delete(AdminAuditLog).where(
                    AdminAuditLog.entity_id == str(partner["user"]["id"])
                )
            )
            session.execute(delete(DeliveryJob).where(DeliveryJob.id == UUID(job_id)))
            session.execute(delete(Rental).where(Rental.id == UUID(rental_id)))
            session.execute(
                delete(RentalNegotiation).where(RentalNegotiation.item_id == UUID(item_id))
            )
            session.execute(delete(Item).where(Item.id == UUID(item_id)))
            session.execute(
                delete(UserRoleAssignment).where(
                    UserRoleAssignment.user_id.in_(
                        [
                            UUID(owner["user"]["id"]),
                            UUID(renter["user"]["id"]),
                            UUID(partner["user"]["id"]),
                        ]
                    )
                )
            )
            session.execute(
                delete(User).where(
                    User.email.in_(
                        [owner_email, renter_email, partner_email, admin_email]
                    )
                )
            )
            session.commit()
        finally:
            session.close()
