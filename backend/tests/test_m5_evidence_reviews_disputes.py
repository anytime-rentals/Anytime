from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.enums import (
    DeliveryApprovalStatus,
    DisputeCategory,
    DisputeStatus,
    EvidenceCheckpointStatus,
    EvidenceMissingReason,
    EvidenceUploadStatus,
    HandoverType,
    RentalEventType,
    RentalStatus,
    ReviewModerationStatus,
    UserRole,
)
from app.core.security import hash_password
from app.models import (
    AdminAuditLog,
    RentalEvidence,
    User,
    UserProfile,
    UserRoleAssignment,
)
from app.services.storage import get_storage_provider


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


def _register_partner(client: TestClient, email: str, name: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "city": "Bengaluru",
            "account_type": "DELIVERY_PARTNER",
            "vehicle_type": "Scooter",
            "service_area": "Bengaluru",
        },
    )
    assert res.status_code == 201
    return res.json()


def _login_admin(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="admin_m5@example.com",
        password_hash=hash_password("AdminPass123!"),
        active_role=UserRole.ADMIN.value,
        is_verified=True,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, full_name="M5 Admin"))
    db_session.add(
        UserRoleAssignment(user_id=admin.id, role=UserRole.ADMIN.value, is_active=True)
    )
    db_session.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_m5@example.com", "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return res.json()["tokens"]["access_token"]


def _create_rental(
    client: TestClient,
    *,
    owner_token: str,
    renter_token: str,
    pickup_mode: str = "SELF",
    return_mode: str = "SELF",
) -> dict:
    item = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "DSLR Kit M5",
            "description": "Camera body, 24-70mm lens, battery pack.",
            "category": "Cameras",
            "condition_summary": "Mint condition",
            "daily_rate_paise": 90000,
            "security_deposit_paise": 250000,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "city": "Bengaluru",
            "allows_self_pickup": True,
            "allows_delivery_pickup": pickup_mode == "DELIVERY",
            "allows_self_return": True,
            "allows_delivery_return": return_mode == "DELIVERY",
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
            "pickup_mode": pickup_mode,
            "return_mode": return_mode,
            "delivery_address": (
                "Indiranagar, Bengaluru" if "DELIVERY" in (pickup_mode, return_mode) else None
            ),
        },
    ).json()
    conf = client.post(
        f"/api/v1/negotiations/{neg['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf.status_code == 200
    return conf.json()


def _upload_and_confirm_evidence(
    client: TestClient,
    *,
    token: str,
    rental_id: str,
    stage: str,
    settings: Settings,
    media_type: str = "IMAGE",
    mime_type: str = "image/jpeg",
    filename: str = "../secret/photo.jpg",
    payload_bytes: bytes = b"\xff\xd8\xff\xe0jpeg-binary-sample-data",
    is_append_only: bool = False,
    dispute_id: str | None = None,
) -> dict:
    presign = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "stage": stage,
            "media_type": media_type,
            "filename": filename,
            "mime_type": mime_type,
            "file_size_bytes": len(payload_bytes),
            "captured_at": datetime.now(UTC).isoformat(),
            "condition_notes": "Checked corners and glass",
            "accessories_notes": "Lens cap + charger present",
            "is_append_only": is_append_only,
            "dispute_id": dispute_id,
        },
    )
    assert presign.status_code == 201
    p_data = presign.json()
    storage = get_storage_provider(settings)
    storage.put_object_bytes(
        object_key=p_data["object_key"],
        content=payload_bytes,
        content_type=mime_type,
    )
    confirm = client.post(
        f"/api/v1/evidence/{p_data['evidence_id']}/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={"description": "Front view"},
    )
    assert confirm.status_code == 200
    return confirm.json()


def test_evidence_checkpoints_validation_locking_cleanup_and_authz(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_ev@example.com", "Owner Ev")
    renter = _register_standard(client, "renter_ev@example.com", "Renter Ev")
    outsider = _register_standard(client, "outsider_ev@example.com", "Outsider Ev")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]

    conf = _create_rental(client, owner_token=owner_token, renter_token=renter_token)
    rental_id = conf["rental"]["id"]
    pass_token = conf["rental_pass_token"]

    # Validation: reject invalid MIME type, MIME/media mismatch, oversized file, outsider upload.
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "a.jpg",
                "mime_type": "image/jpeg",
                "file_size_bytes": 100,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "payload.exe",
                "mime_type": "application/x-msdownload",
                "file_size_bytes": 100,
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "clip.mp4",
                "mime_type": "video/mp4",
                "file_size_bytes": 100,
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "huge.jpg",
                "mime_type": "image/jpeg",
                "file_size_bytes": 999999999,
            },
        ).status_code
        == 400
    )

    # Confirming checkpoint with zero uploaded photos is rejected cleanly.
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 400
    )

    # Test expired upload & failed upload & abandoned cleanup.
    abandoned_presign = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "stage": "PRE_HANDOVER",
            "media_type": "IMAGE",
            "filename": "abandoned.png",
            "mime_type": "image/png",
            "file_size_bytes": 50,
        },
    ).json()
    ev_row = db_session.scalar(
        select(RentalEvidence).where(
            RentalEvidence.id == UUID(abandoned_presign["evidence_id"])
        )
    )
    assert ev_row is not None
    ev_row.upload_expires_at = datetime.now(UTC) - timedelta(seconds=10)
    db_session.commit()
    assert (
        client.post(
            f"/api/v1/evidence/{abandoned_presign['evidence_id']}/confirm",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()["code"]
        == "UPLOAD_URL_EXPIRED"
    )
    cleanup_res = client.post(
        "/api/v1/admin/evidence/cleanup-expired",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert cleanup_res.status_code == 200
    assert cleanup_res.json()["expired_count"] >= 0

    # Owner uploads two PRE_HANDOVER photos, deletes one pre-lock, cannot delete renter's.
    ev_owner_del = _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="delete_me.jpg",
    )
    ev_owner = _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="../../keep_owner.jpg",
    )
    assert "/" not in ev_owner["safe_filename"]
    assert ev_owner["submitter_role"] == "OWNER"

    ev_renter = _upload_and_confirm_evidence(
        client,
        token=renter_token,
        rental_id=rental_id,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="renter_check.png",
        mime_type="image/png",
        payload_bytes=b"\x89PNG\r\n\x1a\npng-binary-sample",
    )
    assert ev_renter["submitter_role"] == "RENTER"

    # Renter cannot delete owner's evidence; owner can delete own before lock.
    assert (
        client.delete(
            f"/api/v1/evidence/{ev_owner_del['id']}",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/evidence/{ev_owner_del['id']}",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 200
    )

    # Signed download URL authorization: participant & admin allowed, outsider 403.
    assert (
        client.get(
            f"/api/v1/evidence/{ev_owner['id']}/download-url",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/evidence/{ev_owner['id']}/download-url",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/evidence/{ev_owner['id']}/download-url",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Evidence submission confirmation does NOT transition rental to ACTIVE.
    cp_owner = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert cp_owner.status_code == 200
    assert cp_owner.json()["status"] == EvidenceCheckpointStatus.OPEN.value
    cp_both = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
        headers={"Authorization": f"Bearer {renter_token}"},
    )
    assert cp_both.status_code == 200
    assert cp_both.json()["status"] == EvidenceCheckpointStatus.SUBMITTED.value
    assert (
        client.get(
            f"/api/v1/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()["status"]
        == RentalStatus.CONFIRMED.value
    )

    # Physical handover uses In-App Handover Code -> transitions to ACTIVE & locks PRE_HANDOVER.
    gen_pick = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    ).json()
    ver_pick = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": gen_pick["handover_code"],
            "rental_pass_token": pass_token,
        },
    )
    assert ver_pick.status_code == 200
    assert ver_pick.json()["rental"]["status"] == RentalStatus.ACTIVE.value

    cps_after_pickup = client.get(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    pre_cp = next(c for c in cps_after_pickup if c["stage"] == "PRE_HANDOVER")
    assert pre_cp["status"] == EvidenceCheckpointStatus.LOCKED.value

    # Cannot delete or non-append-only upload once locked.
    assert (
        client.delete(
            f"/api/v1/evidence/{ev_owner['id']}",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "late.jpg",
                "mime_type": "image/jpeg",
                "file_size_bytes": 100,
            },
        ).status_code
        == 409
    )

    # POST_RETURN: only Owner submits (Renter missing) -> Handover records MISSING_EXCEPTION,
    # never fabricating renter submission!
    _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="POST_RETURN",
        settings=test_settings,
        filename="return_owner.jpg",
    )
    client.post(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints/POST_RETURN/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    gen_ret = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": pass_token,
        },
    ).json()
    ver_ret = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "handover_code": gen_ret["handover_code"],
            "rental_pass_token": pass_token,
        },
    )
    assert ver_ret.status_code == 200
    assert ver_ret.json()["rental"]["status"] == RentalStatus.RETURNED.value

    cps_after_return = client.get(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    post_cp = next(c for c in cps_after_return if c["stage"] == "POST_RETURN")
    assert post_cp["status"] == EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    assert post_cp["exception_reason"] == EvidenceMissingReason.RENTER_MISSING.value


def test_delivery_partner_incident_evidence_privacy_isolation(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_dp@example.com", "Owner DP")
    renter = _register_standard(client, "renter_dp@example.com", "Renter DP")
    partner = _register_partner(client, "partner_ev@example.com", "Courier Ev")
    other_partner = _register_partner(client, "other_p@example.com", "Other Courier")

    client.patch(
        f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
    )
    client.patch(
        f"/api/v1/admin/delivery-partners/{other_partner['user']['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
    )

    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]
    other_token = other_partner["tokens"]["access_token"]

    conf = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    rental_id = conf["rental"]["id"]
    job_id = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]

    # Owner uploads private PRE_HANDOVER evidence.
    owner_ev = _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="PRE_HANDOVER",
        settings=test_settings,
    )

    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )

    # Delivery partner cannot view Owner/Renter private checkpoints or private photos or disputes!
    assert (
        client.get(
            f"/api/v1/evidence/rentals/{rental_id}/checkpoints",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/evidence/{owner_ev['id']}/download-url",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/disputes",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 403
    )

    # Unassigned partner cannot upload to job; assigned partner CAN submit incident evidence.
    assert (
        client.post(
            f"/api/v1/evidence/delivery-jobs/{job_id}/uploads/presign",
            headers={"Authorization": f"Bearer {other_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "inc.jpg",
                "mime_type": "image/jpeg",
                "file_size_bytes": 120,
            },
        ).status_code
        == 403
    )

    presign_p = client.post(
        f"/api/v1/evidence/delivery-jobs/{job_id}/uploads/presign",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "stage": "PRE_HANDOVER",
            "media_type": "IMAGE",
            "filename": "box_dent.jpg",
            "mime_type": "image/jpeg",
            "file_size_bytes": 120,
            "description": "Outer box dent noticed at pickup",
        },
    )
    assert presign_p.status_code == 201
    p_data = presign_p.json()
    get_storage_provider(test_settings).put_object_bytes(
        object_key=p_data["object_key"],
        content=b"\xff\xd8\xff\xe0" + b"x" * 116,
        content_type="image/jpeg",
    )
    client.post(
        f"/api/v1/evidence/{p_data['evidence_id']}/confirm",
        headers={"Authorization": f"Bearer {partner_token}"},
    )

    partner_list = client.get(
        f"/api/v1/evidence/delivery-jobs/{job_id}",
        headers={"Authorization": f"Bearer {partner_token}"},
    ).json()
    assert len(partner_list) == 1
    assert partner_list[0]["submitter_role"] == "DELIVERY_PARTNER"

    # Owner/Renter see both Owner & clearly labeled DELIVERY_PARTNER evidence.
    owner_cps = client.get(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    pre_cp = next(cp for cp in owner_cps if cp["stage"] == "PRE_HANDOVER")
    roles_seen = {item["submitter_role"] for item in pre_cp["evidence_items"]}
    assert roles_seen == {"OWNER", "DELIVERY_PARTNER"}


def test_reviews_moderation_and_full_dispute_lifecycle(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_rd@example.com", "Owner RD")
    renter = _register_standard(client, "renter_rd@example.com", "Renter RD")
    outsider = _register_standard(client, "outsider_rd@example.com", "Outsider RD")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]

    conf = _create_rental(client, owner_token=owner_token, renter_token=renter_token)
    rental_id = conf["rental"]["id"]
    item_id = conf["rental"]["item_id"]
    pass_token = conf["rental_pass_token"]

    # Cannot submit review before rental reaches RETURNED.
    assert (
        client.post(
            f"/api/v1/reviews/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"overall_rating": 5, "comment": "Too early"},
        ).status_code
        == 409
    )

    # Complete rental via In-App Handover Codes -> RETURNED.
    g1 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    ).json()["handover_code"]
    client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": g1,
            "rental_pass_token": pass_token,
        },
    )
    g2 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": pass_token,
        },
    ).json()["handover_code"]
    client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "handover_code": g2,
            "rental_pass_token": pass_token,
        },
    )

    # Owner & Renter both review once; duplicates & outsiders rejected.
    assert (
        client.post(
            f"/api/v1/reviews/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json={"overall_rating": 1, "comment": "Not my rental"},
        ).status_code
        == 403
    )
    r_renter = client.post(
        f"/api/v1/reviews/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "overall_rating": 5,
            "condition_rating": 5,
            "communication_rating": 5,
            "punctuality_rating": 5,
            "comment": "Great camera kit and punctual owner.",
        },
    )
    assert r_renter.status_code == 201
    assert (
        client.post(
            f"/api/v1/reviews/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"overall_rating": 4, "comment": "Duplicate attempt"},
        ).status_code
        == 409
    )
    r_owner = client.post(
        f"/api/v1/reviews/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"overall_rating": 4, "comment": "Renter returned cleanly."},
    )
    assert r_owner.status_code == 201
    rev_id = r_renter.json()["id"]

    # Report review & Admin moderates to HIDDEN -> disappears from public item reviews!
    rep = client.post(
        f"/api/v1/reviews/{rev_id}/report",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"reason": "Inaccurate claim"},
    )
    assert rep.status_code == 201
    mod = client.patch(
        f"/api/v1/admin/reviews/{rev_id}/moderate",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "moderation_status": ReviewModerationStatus.HIDDEN.value,
            "moderation_notes": "Hidden pending review",
        },
    )
    assert mod.status_code == 200
    pub_reviews = client.get(f"/api/v1/reviews/items/{item_id}").json()
    assert all(r["id"] != rev_id for r in pub_reviews)

    # Open Dispute linked to Rental ID + attach append-only evidence even while locked!
    dsp = client.post(
        "/api/v1/disputes",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "category": DisputeCategory.MISSING_ACCESSORIES.value,
            "title": "Battery charger missing on return",
            "description": "Original fast charger was not inside bag on return.",
        },
    )
    assert dsp.status_code == 201
    dispute_id = dsp.json()["id"]

    # Outsider cannot view or comment on dispute.
    assert (
        client.get(
            f"/api/v1/disputes/{dispute_id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )

    # Upload append-only dispute evidence against locked POST_RETURN checkpoint.
    append_ev = _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="POST_RETURN",
        settings=test_settings,
        filename="empty_bag.jpg",
        is_append_only=True,
        dispute_id=dispute_id,
    )
    attached = client.post(
        f"/api/v1/disputes/{dispute_id}/evidence",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"evidence_id": append_ev["id"], "notes": "Photo of bag contents"},
    )
    assert attached.status_code == 200
    assert len(attached.json()["evidence_links"]) == 1

    # Admin updates dispute with internal note, info request, and resolution.
    # Non-admin users cannot post internal notes!
    assert (
        client.post(
            f"/api/v1/disputes/{dispute_id}/messages",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"message_text": "Sneaky internal", "is_internal_admin_note": True},
        ).status_code
        == 403
    )
    client.post(
        f"/api/v1/admin/disputes/{dispute_id}/messages",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "message_text": "CONFIDENTIAL: compare PRE_HANDOVER serial number",
            "is_internal_admin_note": True,
        },
    )
    upd = client.patch(
        f"/api/v1/admin/disputes/{dispute_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "status": DisputeStatus.WAITING_FOR_INFORMATION.value,
            "internal_admin_notes": "Secret admin investigation note",
            "additional_info_requested_from": "RENTER",
            "additional_info_prompt": "Confirm whether charger was packed separately.",
        },
    )
    assert upd.status_code == 200

    # Participant view NEVER sees internal_admin_notes or is_internal_admin_note messages!
    owner_dsp = client.get(
        f"/api/v1/disputes/{dispute_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert "internal_admin_notes" not in owner_dsp
    assert all(m["is_internal_admin_note"] is False for m in owner_dsp["messages"])
    assert owner_dsp["additional_info_prompt"] == "Confirm whether charger was packed separately."

    # Participant cannot resolve/modify dispute status via admin endpoint; Admin resolves.
    assert (
        client.patch(
            f"/api/v1/admin/disputes/{dispute_id}",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"status": "RESOLVED", "resolution_summary": "Self-resolved"},
        ).status_code
        == 403
    )
    resolved = client.patch(
        f"/api/v1/admin/disputes/{dispute_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "status": DisputeStatus.RESOLVED.value,
            "resolution_summary": "Renter confirmed charger left at home and arranged return.",
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == DisputeStatus.RESOLVED.value

    audits = list(
        db_session.scalars(
            select(AdminAuditLog).where(AdminAuditLog.action == "DISPUTE_UPDATED")
        ).all()
    )
    assert len(audits) >= 2


def _setup_approved_partner(
    client: TestClient, *, db_session: Session, email: str
) -> str:
    admin_token = _login_admin(client, db_session)
    partner = _register_partner(client, email, "Audit Courier")
    assert (
        client.patch(
            f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
        ).status_code
        == 200
    )
    return partner["tokens"]["access_token"]


def _run_delivery_leg(
    client: TestClient,
    *,
    rental_id: str,
    job_id: str,
    partner_token: str,
    collection_verifier_token: str,
    dropoff_code_receiver_token: str,
    collection_type: HandoverType,
    dropoff_type: HandoverType,
) -> None:
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/accept",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 200
    )
    col_code = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": collection_type.value,
        },
    ).json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {collection_verifier_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": collection_type.value,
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
        headers={"Authorization": f"Bearer {dropoff_code_receiver_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": dropoff_type.value,
        },
    ).json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": dropoff_type.value,
                "handover_code": drop_code,
            },
        ).status_code
        == 200
    )


def test_stage_aware_checkpoint_locks_across_all_delivery_combinations(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    """Verify both Owner and Renter get evidence opportunities across DELIVERY legs."""
    test_settings.storage_backend_mode = "memory"
    partner_token = _setup_approved_partner(
        client, db_session=db_session, email="stage_partner@example.com"
    )
    owner = _register_standard(client, "stage_owner@example.com", "Stage Owner")
    renter = _register_standard(client, "stage_renter@example.com", "Stage Renter")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]

    # 1) DELIVERY + DELIVERY: both pickup and return have 2 physical handovers each.
    conf_dd = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="DELIVERY",
        return_mode="DELIVERY",
    )
    rental_dd = conf_dd["rental"]["id"]
    jobs_dd = client.get(
        f"/api/v1/delivery/rentals/{rental_dd}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    pickup_job = next(j for j in jobs_dd if j["leg_type"] == "PICKUP")
    return_job = next(j for j in jobs_dd if j["leg_type"] == "RETURN")

    # Owner submits PRE_HANDOVER before handing to delivery partner.
    owner_pre = _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_dd,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="dd_owner_pre.jpg",
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_dd}/checkpoints/PRE_HANDOVER/confirm",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 200
    )

    # Partner collects pickup item -> Owner locks, Renter stays OPEN!
    client.post(
        f"/api/v1/delivery/jobs/{pickup_job['id']}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/delivery/jobs/{pickup_job['id']}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    col_code = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_dd,
            "delivery_job_id": pickup_job["id"],
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
        },
    ).json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_dd,
                "delivery_job_id": pickup_job["id"],
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": col_code,
            },
        ).status_code
        == 200
    )

    # Owner cannot delete or upload pre-handover anymore; checkpoint is NOT locked for Renter.
    assert (
        client.delete(
            f"/api/v1/evidence/{owner_pre['id']}",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 409
    )
    cps = client.get(
        f"/api/v1/evidence/rentals/{rental_dd}/checkpoints",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    pre_cp = next(c for c in cps if c["stage"] == "PRE_HANDOVER")
    assert pre_cp["owner_locked_at"] is not None
    assert pre_cp["renter_locked_at"] is None
    assert pre_cp["locked_at"] is None
    assert pre_cp["status"] == EvidenceCheckpointStatus.OPEN.value

    # Partner delivers to Renter -> Rental becomes ACTIVE; Renter STILL gets PRE_HANDOVER window!
    client.post(
        f"/api/v1/delivery/jobs/{pickup_job['id']}/in-transit",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    drop_code = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_dd,
            "delivery_job_id": pickup_job["id"],
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
        },
    ).json()["handover_code"]
    drop_res = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_dd,
            "delivery_job_id": pickup_job["id"],
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
            "handover_code": drop_code,
        },
    )
    assert drop_res.status_code == 200
    assert (
        client.get(
            f"/api/v1/rentals/{rental_dd}",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).json()["status"]
        == RentalStatus.ACTIVE.value
    )

    # Renter inspects received item & confirms PRE_HANDOVER -> now PRE_HANDOVER locks cleanly!
    _upload_and_confirm_evidence(
        client,
        token=renter_token,
        rental_id=rental_dd,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="dd_renter_pre.jpg",
    )
    renter_pre_cp = client.post(
        f"/api/v1/evidence/rentals/{rental_dd}/checkpoints/PRE_HANDOVER/confirm",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    assert renter_pre_cp["status"] == EvidenceCheckpointStatus.LOCKED.value
    assert renter_pre_cp["renter_locked_at"] is not None
    assert renter_pre_cp["locked_at"] is not None

    # Renter submits POST_RETURN before courier collects return, Owner inspects AFTER dropoff!
    _upload_and_confirm_evidence(
        client,
        token=renter_token,
        rental_id=rental_dd,
        stage="POST_RETURN",
        settings=test_settings,
        filename="dd_renter_post.jpg",
    )
    client.post(
        f"/api/v1/evidence/rentals/{rental_dd}/checkpoints/POST_RETURN/confirm",
        headers={"Authorization": f"Bearer {renter_token}"},
    )
    _run_delivery_leg(
        client,
        rental_id=rental_dd,
        job_id=return_job["id"],
        partner_token=partner_token,
        collection_verifier_token=renter_token,
        dropoff_code_receiver_token=owner_token,
        collection_type=HandoverType.DELIVERY_RETURN_COLLECTION,
        dropoff_type=HandoverType.DELIVERY_RETURN_DROPOFF,
    )

    # Rental is RETURNED; Renter is locked on POST_RETURN, Owner STILL gets inspection window!
    cps_after_ret = client.get(
        f"/api/v1/evidence/rentals/{rental_dd}/checkpoints",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    post_cp = next(c for c in cps_after_ret if c["stage"] == "POST_RETURN")
    assert post_cp["renter_locked_at"] is not None
    assert post_cp["owner_locked_at"] is None
    assert post_cp["status"] == EvidenceCheckpointStatus.OPEN.value

    _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_dd,
        stage="POST_RETURN",
        settings=test_settings,
        filename="dd_owner_post.jpg",
    )
    final_post = client.post(
        f"/api/v1/evidence/rentals/{rental_dd}/checkpoints/POST_RETURN/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert final_post["status"] == EvidenceCheckpointStatus.LOCKED.value
    assert final_post["owner_locked_at"] is not None
    assert final_post["locked_at"] is not None

    # 2) DELIVERY + SELF & SELF + DELIVERY spot-check:
    # DELIVERY + SELF with Owner missing PRE_HANDOVER -> Owner locks as MISSING_EXCEPTION,
    # Renter still submits after delivery, checkpoint stays MISSING_EXCEPTION (never LOCKED!).
    conf_ds = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    rental_ds = conf_ds["rental"]["id"]
    job_ds = client.get(
        f"/api/v1/delivery/rentals/{rental_ds}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]
    _run_delivery_leg(
        client,
        rental_id=rental_ds,
        job_id=job_ds["id"],
        partner_token=partner_token,
        collection_verifier_token=owner_token,
        dropoff_code_receiver_token=renter_token,
        collection_type=HandoverType.DELIVERY_PICKUP_COLLECTION,
        dropoff_type=HandoverType.DELIVERY_PICKUP_DROPOFF,
    )
    _upload_and_confirm_evidence(
        client,
        token=renter_token,
        rental_id=rental_ds,
        stage="PRE_HANDOVER",
        settings=test_settings,
        filename="ds_renter_pre.jpg",
    )
    ds_pre_after = client.post(
        f"/api/v1/evidence/rentals/{rental_ds}/checkpoints/PRE_HANDOVER/confirm",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    assert ds_pre_after["status"] == EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    assert ds_pre_after["exception_reason"] == EvidenceMissingReason.OWNER_MISSING.value
    assert ds_pre_after["locked_at"] is not None

    # SELF + DELIVERY: SELF pickup locks immediately; DELIVERY return lets Owner inspect after.
    conf_sd = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="SELF",
        return_mode="DELIVERY",
    )
    rental_sd = conf_sd["rental"]["id"]
    pass_sd = conf_sd["rental_pass_token"]
    ret_job_sd = client.get(
        f"/api/v1/delivery/rentals/{rental_sd}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]
    g_sd_pick = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_sd,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_sd,
        },
    ).json()["handover_code"]
    client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_sd,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": g_sd_pick,
            "rental_pass_token": pass_sd,
        },
    )
    sd_pre = next(
        c
        for c in client.get(
            f"/api/v1/evidence/rentals/{rental_sd}/checkpoints",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()
        if c["stage"] == "PRE_HANDOVER"
    )
    assert sd_pre["status"] == EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    assert sd_pre["exception_reason"] == EvidenceMissingReason.BOTH_MISSING.value

    _run_delivery_leg(
        client,
        rental_id=rental_sd,
        job_id=ret_job_sd["id"],
        partner_token=partner_token,
        collection_verifier_token=renter_token,
        dropoff_code_receiver_token=owner_token,
        collection_type=HandoverType.DELIVERY_RETURN_COLLECTION,
        dropoff_type=HandoverType.DELIVERY_RETURN_DROPOFF,
    )
    _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_sd,
        stage="POST_RETURN",
        settings=test_settings,
        filename="sd_owner_post.jpg",
    )
    sd_post_after = client.post(
        f"/api/v1/evidence/rentals/{rental_sd}/checkpoints/POST_RETURN/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert sd_post_after["status"] == EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    assert sd_post_after["exception_reason"] == EvidenceMissingReason.RENTER_MISSING.value
    assert sd_post_after["locked_at"] is not None


def test_missing_evidence_exceptions_failures_incidents_and_cancellation(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    """Verify Priority 2: refusal, failed uploads, partner incidents, and cancellation."""
    test_settings.storage_backend_mode = "memory"
    partner_token = _setup_approved_partner(
        client, db_session=db_session, email="p2_partner@example.com"
    )
    owner = _register_standard(client, "p2_owner@example.com", "P2 Owner")
    renter = _register_standard(client, "p2_renter@example.com", "P2 Renter")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]

    # Scenario A: Upload fails + Party refuses + Partner incident reporting.
    conf = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    rental_id = conf["rental"]["id"]
    job_id = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]

    # Failed upload marks FAILED and cannot be used to confirm checkpoint.
    presign_fail = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/uploads/presign",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "stage": "PRE_HANDOVER",
            "media_type": "IMAGE",
            "filename": "broken.jpg",
            "mime_type": "image/jpeg",
            "file_size_bytes": 500,
        },
    ).json()
    failed_ev = client.post(
        f"/api/v1/evidence/{presign_fail['evidence_id']}/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"mark_failed": True},
    )
    assert failed_ev.status_code == 200
    assert failed_ev.json()["upload_status"] == EvidenceUploadStatus.FAILED.value
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 400
    )

    # Owner submits valid photo while Renter refuses -> PARTY_REFUSED persists clearly.
    _upload_and_confirm_evidence(
        client,
        token=owner_token,
        rental_id=rental_id,
        stage="PRE_HANDOVER",
        settings=test_settings,
    )
    client.post(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/confirm",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    exc = client.post(
        f"/api/v1/evidence/rentals/{rental_id}/checkpoints/PRE_HANDOVER/exception",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "reason": EvidenceMissingReason.PARTY_REFUSED.value,
            "notes": "Renter declined to photograph during doorstep check.",
        },
    )
    assert exc.status_code == 200
    assert exc.json()["status"] == EvidenceCheckpointStatus.MISSING_EXCEPTION.value
    assert exc.json()["exception_reason"] == EvidenceMissingReason.PARTY_REFUSED.value

    # Delivery partner accepts & reports incident evidence -> RentalEvent recorded & visible.
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    p_inc = client.post(
        f"/api/v1/evidence/delivery-jobs/{job_id}/uploads/presign",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "stage": "PRE_HANDOVER",
            "media_type": "IMAGE",
            "filename": "scuff.jpg",
            "mime_type": "image/jpeg",
            "file_size_bytes": 100,
            "visible_defects_notes": "Corner scuff noticed before loading.",
        },
    ).json()
    get_storage_provider(test_settings).put_object_bytes(
        object_key=p_inc["object_key"],
        content=b"\xff\xd8\xff\xe0" + b"x" * 96,
        content_type="image/jpeg",
    )
    assert (
        client.post(
            f"/api/v1/evidence/{p_inc['evidence_id']}/confirm",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 200
    )
    history = client.get(
        f"/api/v1/rentals/{rental_id}/events",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert any(
        ev["event_type"] == RentalEventType.EVIDENCE_PARTNER_INCIDENT_REPORTED.value
        for ev in history
    )

    # Scenario B: Cancellation before handover (even when checkpoints weren't opened first)
    # sets CANCELLED / CANCELLED_BEFORE_HANDOVER and rejects further uploads or confirms.
    conf_cancel = _create_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    cancel_rental_id = conf_cancel["rental"]["id"]
    cancel_job_id = client.get(
        f"/api/v1/delivery/rentals/{cancel_rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]
    client.post(
        f"/api/v1/delivery/jobs/{cancel_job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert (
        client.post(
            f"/api/v1/rentals/{cancel_rental_id}/cancel",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"reason": "Trip cancelled"},
        ).status_code
        == 200
    )
    cancelled_cps = client.get(
        f"/api/v1/evidence/rentals/{cancel_rental_id}/checkpoints",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert len(cancelled_cps) == 2
    assert all(
        cp["status"] == EvidenceCheckpointStatus.CANCELLED.value
        and cp["exception_reason"] == EvidenceMissingReason.CANCELLED_BEFORE_HANDOVER.value
        and cp["locked_at"] is not None
        for cp in cancelled_cps
    )
    assert (
        client.post(
            f"/api/v1/evidence/delivery-jobs/{cancel_job_id}/uploads/presign",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "stage": "PRE_HANDOVER",
                "media_type": "IMAGE",
                "filename": "too_late.jpg",
                "mime_type": "image/jpeg",
                "file_size_bytes": 100,
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/evidence/rentals/{cancel_rental_id}/checkpoints/PRE_HANDOVER/confirm",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 409
    )
