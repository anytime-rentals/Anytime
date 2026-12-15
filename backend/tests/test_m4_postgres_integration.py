"""Live PostgreSQL 16 integration tests for M4 concurrent job acceptance & rental integration."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.config import get_settings
from app.core.enums import (
    DeliveryApprovalStatus,
    DeliveryLegStatus,
    HandoverType,
    RentalStatus,
    UserRole,
)
from app.database import get_session_factory
from app.main import create_app
from app.models import (
    DeliveryJob,
    DeliveryPartnerProfile,
    Item,
    Rental,
    RentalNegotiation,
    User,
    UserRoleAssignment,
)

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to run live PostgreSQL 16 integration tests.",
)


def _pg_client() -> TestClient:
    get_settings.cache_clear()
    return TestClient(create_app(get_settings()))


def test_postgres_m4_concurrent_job_acceptance_prevented() -> None:
    with _pg_client() as client:
        tag = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        owner_email = f"pg_m4_owner_{tag}@example.com"
        renter_email = f"pg_m4_renter_{tag}@example.com"
        p1_email = f"pg_m4_p1_{tag}@example.com"
        p2_email = f"pg_m4_p2_{tag}@example.com"

        owner = client.post(
            "/api/v1/auth/register",
            json={
                "email": owner_email,
                "password": "StrongPass123!",
                "full_name": "PG M4 Owner",
            },
        ).json()
        renter = client.post(
            "/api/v1/auth/register",
            json={
                "email": renter_email,
                "password": "StrongPass123!",
                "full_name": "PG M4 Renter",
            },
        ).json()
        p1 = client.post(
            "/api/v1/auth/register",
            json={
                "email": p1_email,
                "password": "StrongPass123!",
                "full_name": "PG Partner 1",
                "account_type": "DELIVERY_PARTNER",
                "vehicle_type": "Scooter",
                "service_area": "Bengaluru",
            },
        ).json()
        p2 = client.post(
            "/api/v1/auth/register",
            json={
                "email": p2_email,
                "password": "StrongPass123!",
                "full_name": "PG Partner 2",
                "account_type": "DELIVERY_PARTNER",
                "vehicle_type": "Bike",
                "service_area": "Bengaluru",
            },
        ).json()

        # Approve both partners directly in DB for isolated race test.
        session = get_session_factory()()
        try:
            for uid in (p1["user"]["id"], p2["user"]["id"]):
                dp = session.scalar(
                    select(DeliveryPartnerProfile).where(
                        DeliveryPartnerProfile.user_id == UUID(uid)
                    )
                )
                assert dp is not None
                dp.approval_status = DeliveryApprovalStatus.APPROVED.value
            session.commit()
        finally:
            session.close()

        item_id = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
            json={
                "title": "PG M4 Tripod",
                "description": "Heavy-duty tripod for PostgreSQL concurrency test.",
                "category": "Cameras",
                "condition_summary": "Good",
                "daily_rate_paise": 60000,
                "security_deposit_paise": 100000,
                "latitude": 12.9716,
                "longitude": 77.5946,
                "city": "Bengaluru",
                "allows_self_pickup": True,
                "allows_delivery_pickup": True,
                "allows_self_return": True,
                "allows_delivery_return": False,
            },
        ).json()["id"]

        start = datetime.now(UTC) + timedelta(days=4)
        end = start + timedelta(days=1)
        neg_id = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {renter['tokens']['access_token']}"},
            json={
                "item_id": item_id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "pickup_mode": "DELIVERY",
                "return_mode": "SELF",
                "delivery_address": "MG Road, Bengaluru",
            },
        ).json()["id"]
        rental_id = client.post(
            f"/api/v1/negotiations/{neg_id}/accept",
            headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
        ).json()["rental"]["id"]

        job_id = client.get(
            f"/api/v1/delivery/rentals/{rental_id}/jobs",
            headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
        ).json()[0]["id"]

        def _accept(token: str) -> tuple[int, dict]:
            with _pg_client() as tc:
                resp = tc.post(
                    f"/api/v1/delivery/jobs/{job_id}/accept",
                    headers={"Authorization": f"Bearer {token}"},
                )
                return resp.status_code, resp.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(
                    _accept,
                    [
                        p1["tokens"]["access_token"],
                        p2["tokens"]["access_token"],
                    ],
                )
            )

        assert sorted(r[0] for r in results) == [200, 409]
        winner = next(r[1] for r in results if r[0] == 200)
        winning_partner_token = (
            p1["tokens"]["access_token"]
            if winner["assigned_partner_id"] == p1["user"]["id"]
            else p2["tokens"]["access_token"]
        )
        assert winner["status"] == DeliveryLegStatus.ACCEPTED.value

        # Now complete DELIVERY pickup collection + concurrent drop-off verification race test!
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
            headers={"Authorization": f"Bearer {winning_partner_token}"},
        )
        col_code = client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {winning_partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            },
        ).json()["handover_code"]

        def _verify_collection() -> tuple[int, dict]:
            with _pg_client() as tc:
                resp = tc.post(
                    "/api/v1/handovers/verify",
                    headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
                    json={
                        "rental_id": rental_id,
                        "delivery_job_id": job_id,
                        "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                        "handover_code": col_code,
                    },
                )
                return resp.status_code, resp.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            verify_results = list(pool.map(lambda _: _verify_collection(), range(2)))
        assert sorted(r[0] for r in verify_results) == [200, 409]

        client.post(
            f"/api/v1/delivery/jobs/{job_id}/in-transit",
            headers={"Authorization": f"Bearer {winning_partner_token}"},
        )
        drop_code = client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {renter['tokens']['access_token']}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
            },
        ).json()["handover_code"]
        drop_done = client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {winning_partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
                "handover_code": drop_code,
            },
        )
        assert drop_done.status_code == 200
        assert drop_done.json()["delivery_job"]["status"] == DeliveryLegStatus.DELIVERED.value
        assert (
            client.get(
                f"/api/v1/rentals/{rental_id}",
                headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
            ).json()["status"]
            == RentalStatus.ACTIVE.value
        )

        # Cleanup created test records.
        session = get_session_factory()()
        try:
            session.execute(
                delete(DeliveryJob).where(DeliveryJob.rental_id == UUID(rental_id))
            )
            session.execute(delete(Rental).where(Rental.id == UUID(rental_id)))
            session.execute(
                delete(RentalNegotiation).where(
                    RentalNegotiation.item_id == UUID(item_id)
                )
            )
            session.execute(delete(Item).where(Item.id == UUID(item_id)))
            session.execute(
                delete(UserRoleAssignment).where(
                    UserRoleAssignment.role == UserRole.DELIVERY_PARTNER.value,
                    UserRoleAssignment.user_id.in_(
                        [UUID(p1["user"]["id"]), UUID(p2["user"]["id"])]
                    ),
                )
            )
            session.execute(
                delete(User).where(
                    User.email.in_([owner_email, renter_email, p1_email, p2_email])
                )
            )
            session.commit()
        finally:
            session.close()
