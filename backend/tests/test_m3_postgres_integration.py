"""Live PostgreSQL 16 integration tests for M3 transactions & concurrency."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.config import get_settings
from app.core.enums import RentalOtpPurpose, RentalStatus
from app.database import get_session_factory
from app.main import create_app
from app.models import Item, Rental, RentalNegotiation, RentalOtp, User
from app.modules.rentals.security_utils import hash_otp

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to run live PostgreSQL 16 integration tests.",
)


def _pg_client() -> TestClient:
    get_settings.cache_clear()
    return TestClient(create_app(get_settings()))


def test_postgres_m3_end_to_end_and_concurrent_confirmation_lock() -> None:
    settings = get_settings()
    with _pg_client() as client:
        unique_tag = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        owner_email = f"pg_owner_{unique_tag}@example.com"
        r1_email = f"pg_r1_{unique_tag}@example.com"
        r2_email = f"pg_r2_{unique_tag}@example.com"

        owner = client.post(
            "/api/v1/auth/register",
            json={
                "email": owner_email,
                "password": "StrongPass123!",
                "full_name": "PG Owner",
            },
        )
        assert owner.status_code == 201
        owner_token = owner.json()["tokens"]["access_token"]

        r1 = client.post(
            "/api/v1/auth/register",
            json={
                "email": r1_email,
                "password": "StrongPass123!",
                "full_name": "PG Renter 1",
            },
        )
        assert r1.status_code == 201
        r1_token = r1.json()["tokens"]["access_token"]

        r2 = client.post(
            "/api/v1/auth/register",
            json={
                "email": r2_email,
                "password": "StrongPass123!",
                "full_name": "PG Renter 2",
            },
        )
        assert r2.status_code == 201
        r2_token = r2.json()["tokens"]["access_token"]

        item_res = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "title": "PG Integration Generator",
                "description": "Portable inverter generator for PostgreSQL lock test.",
                "category": "Power",
                "condition_summary": "Serviced",
                "daily_rate_paise": 150000,
                "security_deposit_paise": 300000,
                "latitude": 12.9716,
                "longitude": 77.5946,
                "city": "Bengaluru",
                "allows_self_pickup": True,
                "allows_self_return": True,
            },
        )
        assert item_res.status_code == 201
        item_id = item_res.json()["id"]

        start = datetime.now(UTC) + timedelta(days=5)
        end = start + timedelta(days=2)

        neg1 = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {r1_token}"},
            json={
                "item_id": item_id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
            },
        ).json()
        neg2 = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {r2_token}"},
            json={
                "item_id": item_id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
            },
        ).json()

        # Concurrent confirmation race test against PostgreSQL SELECT ... FOR UPDATE.
        def _accept(neg_id: str) -> tuple[int, dict]:
            with _pg_client() as thread_client:
                resp = thread_client.post(
                    f"/api/v1/negotiations/{neg_id}/accept",
                    headers={"Authorization": f"Bearer {owner_token}"},
                )
                return resp.status_code, resp.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_accept, [neg1["id"], neg2["id"]]))

        statuses = sorted(r[0] for r in results)
        assert statuses == [200, 409]

        winning_payload = next(r[1] for r in results if r[0] == 200)
        winning_rental_id = winning_payload["rental"]["id"]
        winning_pass = winning_payload["rental_pass_token"]
        winning_renter_token = (
            r1_token
            if winning_payload["rental"]["renter_id"] == r1.json()["user"]["id"]
            else r2_token
        )

        # Complete SELF pickup and SELF return against live PostgreSQL.
        init_pickup = client.post(
            f"/api/v1/rentals/{winning_rental_id}/pickup/initiate",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"rental_pass_token": winning_pass},
        )
        assert init_pickup.status_code == 200

        session = get_session_factory()()
        try:
            pickup_otp = session.scalar(
                select(RentalOtp).where(
                    RentalOtp.rental_id == UUID(winning_rental_id),
                    RentalOtp.purpose == RentalOtpPurpose.PICKUP.value,
                )
            )
            assert pickup_otp is not None
            pickup_otp.otp_hash = hash_otp(
                rental_id=UUID(winning_rental_id),
                purpose=RentalOtpPurpose.PICKUP.value,
                salt=pickup_otp.otp_salt,
                otp="112233",
                secret_key=settings.jwt_secret_key,
            )
            session.commit()
        finally:
            session.close()

        active_res = client.post(
            f"/api/v1/rentals/{winning_rental_id}/pickup/verify",
            headers={"Authorization": f"Bearer {winning_renter_token}"},
            json={"otp": "112233", "rental_pass_token": winning_pass},
        )
        assert active_res.status_code == 200
        assert active_res.json()["status"] == RentalStatus.ACTIVE.value

        init_return = client.post(
            f"/api/v1/rentals/{winning_rental_id}/return/initiate",
            headers={"Authorization": f"Bearer {winning_renter_token}"},
            json={"rental_pass_token": winning_pass},
        )
        assert init_return.status_code == 200

        session = get_session_factory()()
        try:
            return_otp = session.scalar(
                select(RentalOtp).where(
                    RentalOtp.rental_id == UUID(winning_rental_id),
                    RentalOtp.purpose == RentalOtpPurpose.RETURN.value,
                )
            )
            assert return_otp is not None
            return_otp.otp_hash = hash_otp(
                rental_id=UUID(winning_rental_id),
                purpose=RentalOtpPurpose.RETURN.value,
                salt=return_otp.otp_salt,
                otp="445566",
                secret_key=settings.jwt_secret_key,
            )
            session.commit()
        finally:
            session.close()

        returned_res = client.post(
            f"/api/v1/rentals/{winning_rental_id}/return/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"otp": "445566", "rental_pass_token": winning_pass},
        )
        assert returned_res.status_code == 200
        assert returned_res.json()["status"] == RentalStatus.RETURNED.value

        # Cleanup test rows created in live Postgres so dev DB stays tidy.
        session = get_session_factory()()
        try:
            session.execute(delete(Rental).where(Rental.id == UUID(winning_rental_id)))
            session.execute(
                delete(RentalNegotiation).where(
                    RentalNegotiation.item_id == UUID(item_id)
                )
            )
            session.execute(delete(Item).where(Item.id == UUID(item_id)))
            session.execute(
                delete(User).where(User.email.in_([owner_email, r1_email, r2_email]))
            )
            session.commit()
        finally:
            session.close()
