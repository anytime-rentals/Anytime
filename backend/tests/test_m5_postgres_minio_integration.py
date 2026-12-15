"""Live PostgreSQL 16 + MinIO S3 integration tests for M5."""

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.config import get_settings
from app.core.enums import (
    DisputeCategory,
    DisputeStatus,
    EvidenceCheckpointStatus,
    HandoverType,
    RentalStatus,
    UserRole,
)
from app.core.security import hash_password
from app.database import get_session_factory
from app.main import create_app
from app.models import (
    AdminAuditLog,
    Item,
    Rental,
    RentalDispute,
    RentalEvidenceCheckpoint,
    RentalNegotiation,
    RentalReview,
    User,
    UserProfile,
    UserRoleAssignment,
)

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to run live PostgreSQL 16 & MinIO tests.",
)


def _pg_client() -> TestClient:
    get_settings.cache_clear()
    return TestClient(create_app(get_settings()))


def test_postgres_minio_m5_presigned_upload_download_checkpoint_review_dispute() -> None:
    settings = get_settings()
    assert settings.storage_backend_mode == "s3"

    with _pg_client() as client:
        tag = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        owner_email = f"pg_m5_owner_{tag}@example.com"
        renter_email = f"pg_m5_renter_{tag}@example.com"
        admin_email = f"pg_m5_admin_{tag}@example.com"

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
            session.add(UserProfile(user_id=admin.id, full_name="PG M5 Admin"))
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
                "full_name": "PG M5 Owner",
            },
        ).json()
        renter = client.post(
            "/api/v1/auth/register",
            json={
                "email": renter_email,
                "password": "StrongPass123!",
                "full_name": "PG M5 Renter",
            },
        ).json()
        owner_token = owner["tokens"]["access_token"]
        renter_token = renter["tokens"]["access_token"]

        item_id = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "title": "PG M5 Drone",
                "description": "4K foldable drone for live PG + MinIO verification.",
                "category": "Drones",
                "condition_summary": "Excellent",
                "daily_rate_paise": 120000,
                "security_deposit_paise": 300000,
                "latitude": 12.9716,
                "longitude": 77.5946,
                "city": "Bengaluru",
                "allows_self_pickup": True,
                "allows_delivery_pickup": False,
                "allows_self_return": True,
                "allows_delivery_return": False,
            },
        ).json()["id"]

        start = datetime.now(UTC) + timedelta(days=3)
        end = start + timedelta(days=2)
        neg_id = client.post(
            "/api/v1/negotiations",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"item_id": item_id, "start_at": start.isoformat(), "end_at": end.isoformat()},
        ).json()["id"]
        conf = client.post(
            f"/api/v1/negotiations/{neg_id}/accept",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()
        rental_id = conf["rental"]["id"]
        pass_token = conf["rental_pass_token"]

        # Real S3 SigV4 presigned PUT upload directly to MinIO for both Owner and Renter.
        sample_bytes = b"\xff\xd8\xff\xe0MINIO_REAL_EVIDENCE_BYTES"
        uploaded_ids: list[str] = []
        uploaded_object_key = ""
        for tok, fname in [(owner_token, "owner_pre.jpg"), (renter_token, "renter_pre.jpg")]:
            presign = client.post(
                f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
                headers={"Authorization": f"Bearer {tok}"},
                json={
                    "stage": "PRE_HANDOVER",
                    "media_type": "IMAGE",
                    "filename": fname,
                    "mime_type": "image/jpeg",
                    "file_size_bytes": len(sample_bytes),
                },
            )
            assert presign.status_code == 201
            pdata = presign.json()
            uploaded_object_key = pdata["object_key"]

            put_res = httpx.put(
                pdata["upload_url"],
                headers=pdata["required_headers"],
                content=sample_bytes,
                timeout=10.0,
            )
            assert put_res.status_code in (200, 204)

            confirm = client.post(
                f"/api/v1/evidence/{pdata['evidence_id']}/confirm",
                headers={"Authorization": f"Bearer {tok}"},
            )
            assert confirm.status_code == 200
            assert confirm.json()["file_size_bytes"] == len(sample_bytes)
            uploaded_ids.append(pdata["evidence_id"])

            assert (
                client.post(
                    f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
                    headers={"Authorization": f"Bearer {tok}"},
                ).status_code
                == 200
            )

        # Verify unauthenticated public MinIO access is DENIED (403),
        # while signed GET returns exact bytes!
        raw_public_res = httpx.get(
            f"{settings.storage_endpoint.rstrip('/')}/{settings.storage_bucket}/{uploaded_object_key}",
            timeout=5.0,
        )
        assert raw_public_res.status_code == 403

        dl = client.get(
            f"/api/v1/evidence/{uploaded_ids[0]}/download-url",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).json()
        dl_bytes = httpx.get(dl["download_url"], timeout=10.0)
        assert dl_bytes.status_code == 200
        assert dl_bytes.content == sample_bytes

        # Complete SELF_PICKUP & SELF_RETURN handovers, locking PRE_HANDOVER cleanly.
        g_pick = client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "rental_pass_token": pass_token,
            },
        ).json()["handover_code"]
        assert (
            client.post(
                "/api/v1/handovers/verify",
                headers={"Authorization": f"Bearer {owner_token}"},
                json={
                    "rental_id": rental_id,
                    "handover_type": HandoverType.SELF_PICKUP.value,
                    "handover_code": g_pick,
                    "rental_pass_token": pass_token,
                },
            ).json()["rental"]["status"]
            == RentalStatus.ACTIVE.value
        )

        cps = client.get(
            f"/api/v1/evidence/rentals/{rental_id}/checkpoints",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()
        pre_cp = next(c for c in cps if c["stage"] == "PRE_HANDOVER")
        assert pre_cp["status"] == EvidenceCheckpointStatus.LOCKED.value
        assert pre_cp["owner_locked_at"] is not None
        assert pre_cp["renter_locked_at"] is not None

        g_ret = client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_RETURN.value,
                "rental_pass_token": pass_token,
            },
        ).json()["handover_code"]
        assert (
            client.post(
                "/api/v1/handovers/verify",
                headers={"Authorization": f"Bearer {renter_token}"},
                json={
                    "rental_id": rental_id,
                    "handover_type": HandoverType.SELF_RETURN.value,
                    "handover_code": g_ret,
                    "rental_pass_token": pass_token,
                },
            ).json()["rental"]["status"]
            == RentalStatus.RETURNED.value
        )

        # Submit Review & Dispute + Admin Resolution against PostgreSQL 16.
        rev = client.post(
            f"/api/v1/reviews/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"overall_rating": 5, "comment": "MinIO & PG flow worked."},
        )
        assert rev.status_code == 201
        dsp = client.post(
            "/api/v1/disputes",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "category": DisputeCategory.OTHER.value,
                "title": "PG Integration Dispute",
                "description": "Attached pre-handover evidence for verification.",
                "evidence_ids": [uploaded_ids[0]],
            },
        )
        assert dsp.status_code == 201
        res_dsp = client.patch(
            f"/api/v1/admin/disputes/{dsp.json()['id']}",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "status": DisputeStatus.RESOLVED.value,
                "resolution_summary": "Verified in PG + MinIO test.",
            },
        )
        assert res_dsp.status_code == 200

        # Cleanup test rows & MinIO test objects.
        session = get_session_factory()()
        try:
            session.execute(
                delete(AdminAuditLog).where(AdminAuditLog.entity_id == str(dsp.json()["id"]))
            )
            session.execute(
                delete(RentalDispute).where(RentalDispute.rental_id == UUID(rental_id))
            )
            session.execute(
                delete(RentalReview).where(RentalReview.rental_id == UUID(rental_id))
            )
            session.execute(
                delete(RentalEvidenceCheckpoint).where(
                    RentalEvidenceCheckpoint.rental_id == UUID(rental_id)
                )
            )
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
                        ]
                    )
                )
            )
            session.execute(
                delete(User).where(User.email.in_([owner_email, renter_email, admin_email]))
            )
            session.commit()
        finally:
            session.close()
