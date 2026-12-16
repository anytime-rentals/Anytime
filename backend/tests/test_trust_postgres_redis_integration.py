"""Live PostgreSQL 16 + Redis + MinIO integration tests for Trust, Chat & Security."""

from __future__ import annotations

import io
import os
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.core.enums import AdminPermissionScope, DeliveryApprovalStatus, UserRole
from app.core.security import hash_password
from app.database import get_session_factory
from app.main import create_app
from app.models import User, UserProfile, UserRoleAssignment

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to run live PostgreSQL 16 + Redis + MinIO tests.",
)


def _pg_client() -> TestClient:
    get_settings.cache_clear()
    return TestClient(create_app(get_settings()))


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(245, 197, 66)).save(buf, format="PNG")
    return buf.getvalue()


def test_postgres_redis_minio_trust_kyc_chat_notifications_and_readiness() -> None:
    settings = get_settings()
    assert settings.storage_backend_mode == "s3"

    with _pg_client() as client:
        tag = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        admin_email = f"pg_trust_admin_{tag}@example.com"
        owner_email = f"pg_trust_owner_{tag}@example.com"
        renter_email = f"pg_trust_renter_{tag}@example.com"
        partner_email = f"pg_trust_partner_{tag}@example.com"

        session = get_session_factory()()
        try:
            admin = User(
                email=admin_email,
                password_hash=hash_password("AdminPass123!"),
                active_role=UserRole.ADMIN.value,
                is_verified=True,
                email_verified=True,
                is_active=True,
            )
            session.add(admin)
            session.flush()
            session.add(UserProfile(user_id=admin.id, full_name="PG Trust Admin"))
            session.add(
                UserRoleAssignment(
                    user_id=admin.id,
                    role=UserRole.ADMIN.value,
                    admin_scope=AdminPermissionScope.SUPER_ADMIN.value,
                    is_active=True,
                )
            )
            session.commit()
        finally:
            session.close()

        # Verify live /api/v1/health/ready reports DB & Redis connected
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        assert ready.json()["database"] == "connected"
        assert ready.json()["redis"]["status"] == "connected"

        admin_token = client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": "AdminPass123!"},
        ).json()["tokens"]["access_token"]

        owner = client.post(
            "/api/v1/auth/register",
            json={
                "email": owner_email,
                "password": "StrongPass123!",
                "full_name": "PG Trust Owner",
                "city": "Bengaluru",
            },
        ).json()
        renter = client.post(
            "/api/v1/auth/register",
            json={
                "email": renter_email,
                "password": "StrongPass123!",
                "full_name": "PG Trust Renter",
                "city": "Bengaluru",
            },
        ).json()
        partner = client.post(
            "/api/v1/auth/register",
            json={
                "email": partner_email,
                "password": "StrongPass123!",
                "full_name": "PG Trust Partner",
                "account_type": "DELIVERY_PARTNER",
                "vehicle_type": "Two-Wheeler",
                "vehicle_details": "KA05TR1234",
                "service_area": "Bengaluru",
                "contact_phone": "+919988776655",
            },
        ).json()

        owner_token = owner["tokens"]["access_token"]
        renter_token = renter["tokens"]["access_token"]
        partner_token = partner["tokens"]["access_token"]
        assert (
            client.patch(
                f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
            ).status_code
            == 200
        )

        # Real MinIO upload for Avatar & Private KYC document
        png = _png_bytes()
        av_res = client.post(
            "/api/v1/users/me/avatar",
            headers={"Authorization": f"Bearer {owner_token}", "Content-Type": "image/png"},
            content=png,
        )
        assert av_res.status_code == 201
        assert client.get(av_res.json()["avatar_url"]).status_code == 200

        presign_kyc = client.post(
            "/api/v1/verifications/identity/presign",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "document_type": "NATIONAL_ID",
                "filename": "id_card.png",
                "mime_type": "image/png",
                "file_size_bytes": len(png),
            },
        ).json()
        put_kyc = httpx.put(
            presign_kyc["upload_url"],
            content=png,
            headers=presign_kyc["required_headers"],
            timeout=10.0,
        )
        assert put_kyc.status_code in (200, 204)
        sub_kyc = client.post(
            "/api/v1/verifications/identity/submit",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"verification_id": presign_kyc["verification_id"]},
        )
        assert sub_kyc.status_code == 200
        doc_dl = client.post(
            f"/api/v1/admin/verifications/{presign_kyc['verification_id']}/document-url",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"reason": "Verify national ID before owner approval"},
        )
        assert doc_dl.status_code == 200
        dl_bytes = httpx.get(doc_dl.json()["download_url"], timeout=10.0)
        assert dl_bytes.status_code == 200 and dl_bytes.content.startswith(b"\x89PNG")

        # Create delivery rental + live chat via WebSocket over Redis-enabled backend
        item_id = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "title": "PG Live Chat Audio Kit",
                "description": "Studio field recorder kit with optional courier.",
                "category": "Audio & Video",
                "condition_summary": "Excellent",
                "daily_rate_paise": 90000,
                "security_deposit_paise": 250000,
                "latitude": 12.9716,
                "longitude": 77.5946,
                "city": "Bengaluru",
                "allows_self_pickup": True,
                "allows_delivery_pickup": True,
                "allows_self_return": True,
                "allows_delivery_return": False,
            },
        ).json()["id"]
        start = datetime.now(UTC) + timedelta(days=2)
        end = start + timedelta(days=2)
        neg_id = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "item_id": item_id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "pickup_mode": "DELIVERY",
                "return_mode": "SELF",
                "pickup_address": "MG Road",
                "delivery_address": "HSR Layout",
            },
        ).json()["id"]
        rental_id = client.post(
            f"/api/v1/negotiations/{neg_id}/accept",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()["rental"]["id"]
        job_id = client.get(
            f"/api/v1/delivery/rentals/{rental_id}/jobs",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()[0]["id"]
        assert (
            client.post(
                f"/api/v1/delivery/jobs/{job_id}/accept",
                headers={"Authorization": f"Bearer {partner_token}"},
            ).status_code
            == 200
        )

        # Dual WebSocket test: Renter sends message over WS and Partner receives live broadcast
        with client.websocket_connect(
            f"/api/v1/chat/ws/jobs/{job_id}?token={partner_token}"
        ) as ws_partner:
            snap = ws_partner.receive_json()
            assert snap["type"] == "chat_snapshot"
            with client.websocket_connect(
                f"/api/v1/chat/ws/jobs/{job_id}?token={renter_token}"
            ) as ws_renter:
                _ = ws_renter.receive_json()
                ws_renter.send_json(
                    {"type": "send_message", "body": "Gate code is shared at door."}
                )
                ack = ws_renter.receive_json()
                assert ack["type"] == "message_ack"
            evt = ws_partner.receive_json()
            assert evt["type"] == "chat_message"
            assert "Gate code is shared at door." in evt["message"]["body"]

        # Verify Admin metrics endpoint reflects Redis & pool
        m = client.get(
            "/api/v1/admin/observability/metrics",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert m.status_code == 200
        assert m.json()["redis"]["status"] == "connected"
