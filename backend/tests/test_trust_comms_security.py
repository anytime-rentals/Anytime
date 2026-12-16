"""Comprehensive tests for Trust, Identity, Reputation, Delivery Chat, Notifications & Security."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.core.enums import (
    AdminPermissionScope,
    DeliveryApprovalStatus,
    HandoverType,
    RentalStatus,
    UserRole,
)
from app.core.security import hash_password
from app.models import (
    DeliveryConversation,
    DeliveryJob,
    Notification,
    User,
    UserProfile,
    UserRoleAssignment,
    UserVerification,
)
from app.services.storage import get_storage_provider


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(245, 197, 66)).save(buf, format="PNG")
    return buf.getvalue()


def _create_admin(
    db_session: Session,
    *,
    email: str,
    admin_scope: AdminPermissionScope = AdminPermissionScope.SUPER_ADMIN,
) -> User:
    admin = User(
        email=email,
        password_hash=hash_password("AdminPass123!"),
        active_role=UserRole.ADMIN.value,
        is_verified=True,
        email_verified=True,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, full_name=f"Admin {admin_scope.value}"))
    db_session.add(
        UserRoleAssignment(
            user_id=admin.id,
            role=UserRole.ADMIN.value,
            admin_scope=admin_scope.value,
            is_active=True,
        )
    )
    db_session.commit()
    return admin


def _login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _register_user(client: TestClient, email: str, name: str, phone: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "phone": phone,
            "city": "Bengaluru",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _register_partner(client: TestClient, email: str, name: str, admin_token: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "account_type": "DELIVERY_PARTNER",
            "vehicle_type": "Two-Wheeler",
            "vehicle_details": "KA01XY9988",
            "service_area": "Bengaluru",
            "verification_doc_ref": "DL-TRUST-001",
            "contact_phone": "+919900112233",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    partner_id = data["user"]["id"]
    dec = client.patch(
        f"/api/v1/admin/delivery-partners/{partner_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": DeliveryApprovalStatus.APPROVED.value},
    )
    assert dec.status_code == 200, dec.text
    return data


def _setup_delivery_rental(
    client: TestClient,
    *,
    owner_token: str,
    renter_token: str,
    partner_token: str,
) -> tuple[str, str, str]:
    item_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Trust Camera Kit",
            "description": "Mirrorless body and prime lens for delivery + review tests.",
            "category": "Cameras",
            "condition_summary": "Like new",
            "daily_rate_paise": 150000,
            "security_deposit_paise": 400000,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "city": "Bengaluru",
            "pickup_address": "Secret Private Flat 4B, Indiranagar",
            "allows_self_pickup": True,
            "allows_delivery_pickup": True,
            "allows_self_return": True,
            "allows_delivery_return": False,
        },
    )
    assert item_res.status_code == 201, item_res.text
    item_id = item_res.json()["id"]

    start = datetime.now(UTC) + timedelta(days=2)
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
            "pickup_address": "100 Feet Road, Indiranagar",
            "delivery_address": "Koramangala 4th Block",
            "delivery_latitude": 12.9352,
            "delivery_longitude": 77.6245,
        },
    )
    assert neg.status_code == 201, neg.text
    neg_id = neg.json()["id"]

    conf = client.post(
        f"/api/v1/negotiations/{neg_id}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf.status_code == 200, conf.text
    rental_data = conf.json()
    rental_id = rental_data["rental"]["id"]
    pass_token = rental_data["rental_pass_token"]

    jobs = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert jobs.status_code == 200, jobs.text
    job_id = jobs.json()[0]["id"]

    acc = client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert acc.status_code == 200, acc.text
    return rental_id, pass_token, job_id


def test_unified_profile_public_private_isolation_avatar_prefs_export_and_deletion(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    owner = _register_user(client, "alice_trust@example.com", "Alice Trust", "+919876500001")
    outsider = _register_user(client, "bob_outsider@example.com", "Bob Viewer", "+919876500002")
    owner_id = owner["user"]["id"]
    owner_token = owner["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]

    # Update personal bio & neighborhood
    upd = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "bio": "Careful gear owner & filmmaker",
            "neighborhood": "Indiranagar",
            "preferred_latitude": 12.9784,
            "preferred_longitude": 77.6408,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["profile"]["bio"] == "Careful gear owner & filmmaker"
    assert upd.json()["email"] == "alice_trust@example.com"

    # Reject non-image avatar spoofing (HTML claiming image/png)
    bad_avatar = client.post(
        "/api/v1/users/me/avatar",
        headers={
            "Authorization": f"Bearer {owner_token}",
            "Content-Type": "image/png",
        },
        content=b"<html><script>alert(1)</script></html>",
    )
    assert bad_avatar.status_code == 422

    # Upload real PNG avatar -> Pillow validates + generates thumbnail + serves from private store
    png_bytes = _make_png_bytes()
    good_avatar = client.post(
        "/api/v1/users/me/avatar",
        headers={
            "Authorization": f"Bearer {owner_token}",
            "Content-Type": "image/png",
        },
        content=png_bytes,
    )
    assert good_avatar.status_code == 201, good_avatar.text
    avatar_url = good_avatar.json()["avatar_url"]
    assert avatar_url.startswith("/api/v1/users/avatar-content/avatars/")
    fetched = client.get(avatar_url)
    assert fetched.status_code == 200
    assert fetched.content.startswith(b"\x89PNG")
    # Path traversal / non-avatar prefix blocked
    assert client.get("/api/v1/users/avatar-content/kyc/secret.png").status_code == 403

    # Unified Profile Dashboard
    dash = client.get(
        "/api/v1/users/me/dashboard",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert dash.status_code == 200, dash.text
    assert dash.json()["owner_stats"]["role"] == "OWNER"
    assert dash.json()["renter_stats"]["role"] == "RENTER"
    assert dash.json()["verification_statuses"]["EMAIL"] == "NOT_STARTED"

    # Strict public vs private separation on public profile endpoint
    pub = client.get(f"/api/v1/users/{owner_id}/public-profile")
    assert pub.status_code == 200
    pub_json = pub.json()
    assert pub_json["display_name"] == "Alice Trust"
    assert pub_json["bio"] == "Careful gear owner & filmmaker"
    assert "email" not in pub_json
    assert "phone" not in pub_json
    assert "pickup_address" not in pub_json
    assert "alice_trust@example.com" not in pub.text
    assert "+919876500001" not in pub.text

    # Preferences & Notification suppression
    pref_get = client.get(
        "/api/v1/users/me/preferences",
        headers={"Authorization": f"Bearer {outsider_token}"},
    )
    assert pref_get.status_code == 200
    pref_patch = client.patch(
        "/api/v1/users/me/preferences",
        headers={"Authorization": f"Bearer {outsider_token}"},
        json={"quiet_mode_enabled": True, "show_read_receipts": False},
    )
    assert pref_patch.status_code == 200
    assert pref_patch.json()["quiet_mode_enabled"] is True

    # Data export + deletion request
    exp = client.post(
        "/api/v1/users/me/data-export",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert exp.status_code == 201
    assert exp.json()["bundle"]["account"]["email"] == "alice_trust@example.com"

    del_req = client.post(
        "/api/v1/users/me/deletion-request",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"reason": "No longer renting equipment", "confirm_phrase": "DELETE_MY_ACCOUNT"},
    )
    assert del_req.status_code == 200
    assert del_req.json()["status"] == "REQUESTED"


def test_identity_phone_email_verification_and_granular_admin_access_controls(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    _create_admin(
        db_session,
        email="super_admin_trust@example.com",
        admin_scope=AdminPermissionScope.SUPER_ADMIN,
    )
    _create_admin(
        db_session,
        email="ops_admin_trust@example.com",
        admin_scope=AdminPermissionScope.OPERATIONS,
    )
    super_token = _login(client, "super_admin_trust@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]
    ops_token = _login(client, "ops_admin_trust@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]

    user = _register_user(client, "kyc_user@example.com", "KYC User", "+919800001122")
    other = _register_user(client, "kyc_other@example.com", "KYC Other", "+919800001199")
    user_token = user["tokens"]["access_token"]
    other_token = other["tokens"]["access_token"]

    # Contact Email Verification (OTP hidden unless expose_dev_otp=True in dev/test)
    req_hidden = client.post(
        "/api/v1/verifications/contact/request",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"scope": "PHONE"},
    )
    assert req_hidden.status_code == 200
    assert req_hidden.json()["dev_code"] is None

    test_settings.expose_dev_otp = True
    req_email = client.post(
        "/api/v1/verifications/contact/request",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"scope": "EMAIL"},
    )
    assert req_email.status_code == 200
    email_code = req_email.json()["dev_code"]
    assert len(email_code) == 6
    conf_email = client.post(
        "/api/v1/verifications/contact/confirm",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"scope": "EMAIL", "code": email_code},
    )
    assert conf_email.status_code == 200
    assert conf_email.json()["status"] == "APPROVED"

    # Identity KYC document presign + reject SVG spoof on submit
    presign_bad = client.post(
        "/api/v1/verifications/identity/presign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "document_type": "DRIVING_LICENSE",
            "filename": "id.png",
            "mime_type": "image/png",
            "file_size_bytes": 120,
        },
    ).json()
    storage = get_storage_provider(test_settings)
    ver_row_bad = db_session.scalar(
        select(UserVerification).where(
            UserVerification.id == UUID(presign_bad["verification_id"])
        )
    )
    assert ver_row_bad is not None and ver_row_bad.document_object_key
    storage.put_object_bytes(
        object_key=ver_row_bad.document_object_key,
        content=b"<svg onload=alert(1)></svg>".ljust(120, b" "),
        content_type="image/png",
    )
    bad_submit = client.post(
        "/api/v1/verifications/identity/submit",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"verification_id": presign_bad["verification_id"], "submitted_note": "My ID"},
    )
    assert bad_submit.status_code == 422

    # Valid PNG KYC upload + IDOR check + Admin review + resubmission flow
    png_bytes = _make_png_bytes()
    presign_ok = client.post(
        "/api/v1/verifications/identity/presign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "document_type": "DRIVING_LICENSE",
            "filename": "dl_front.png",
            "mime_type": "image/png",
            "file_size_bytes": len(png_bytes),
        },
    ).json()
    ver_id = presign_ok["verification_id"]
    ver_row = db_session.scalar(select(UserVerification).where(UserVerification.id == UUID(ver_id)))
    assert ver_row is not None and ver_row.document_object_key
    storage.put_object_bytes(
        object_key=ver_row.document_object_key,
        content=png_bytes,
        content_type="image/png",
    )
    # IDOR: another user cannot submit someone else's verification
    assert (
        client.post(
            "/api/v1/verifications/identity/submit",
            headers={"Authorization": f"Bearer {other_token}"},
            json={"verification_id": ver_id},
        ).status_code
        == 404
    )
    sub_ok = client.post(
        "/api/v1/verifications/identity/submit",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"verification_id": ver_id, "submitted_note": "Clear front scan"},
    )
    assert sub_ok.status_code == 200
    assert sub_ok.json()["status"] == "PENDING"

    # Granular RBAC: OPERATIONS admin CANNOT view KYC list or request document URL
    assert (
        client.get(
            "/api/v1/admin/verifications",
            headers={"Authorization": f"Bearer {ops_token}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/admin/verifications/{ver_id}/document-url",
            headers={"Authorization": f"Bearer {ops_token}"},
            json={"reason": "Trying without trust scope"},
        ).status_code
        == 403
    )
    # Reason shorter than 8 chars rejected even for SUPER_ADMIN
    assert (
        client.post(
            f"/api/v1/admin/verifications/{ver_id}/document-url",
            headers={"Authorization": f"Bearer {super_token}"},
            json={"reason": "short"},
        ).status_code
        == 422
    )
    doc_url = client.post(
        f"/api/v1/admin/verifications/{ver_id}/document-url",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"reason": "Verify name matches account owner"},
    )
    assert doc_url.status_code == 200
    assert "download_url" in doc_url.json()

    # Admin requests resubmission, then approves updated submission
    resub = client.patch(
        f"/api/v1/admin/verifications/{ver_id}",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"status": "RESUBMISSION_REQUIRED", "rejection_reason": "Edge cut off"},
    )
    assert resub.status_code == 200
    assert resub.json()["status"] == "RESUBMISSION_REQUIRED"

    # User re-submits after RESUBMISSION_REQUIRED and Admin approves
    sub_again = client.post(
        "/api/v1/verifications/identity/submit",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"verification_id": ver_id, "submitted_note": "Full frame uploaded"},
    )
    assert sub_again.status_code == 200
    approve = client.patch(
        f"/api/v1/admin/verifications/{ver_id}",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"status": "APPROVED"},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "APPROVED"

    pub_after = client.get(f"/api/v1/users/{user['user']['id']}/public-profile").json()
    assert pub_after["is_email_verified"] is True
    assert pub_after["is_identity_verified"] is True


def test_delivery_chat_sanitization_ws_revocation_report_retention_and_partner_reviews(
    client: TestClient,
    db_session: Session,
) -> None:
    _create_admin(
        db_session,
        email="trust_chat_admin@example.com",
        admin_scope=AdminPermissionScope.SUPER_ADMIN,
    )
    _create_admin(
        db_session,
        email="ops_chat_blocked@example.com",
        admin_scope=AdminPermissionScope.OPERATIONS,
    )
    admin_token = _login(client, "trust_chat_admin@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]
    ops_token = _login(client, "ops_chat_blocked@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]

    owner = _register_user(client, "chat_owner@example.com", "Owner Chat", "+919700001001")
    renter = _register_user(client, "chat_renter@example.com", "Renter Chat", "+919700001002")
    outsider = _register_user(client, "chat_out@example.com", "Outsider Chat", "+919700001003")
    partner1 = _register_partner(client, "chat_p1@example.com", "Partner One", admin_token)
    partner2 = _register_partner(client, "chat_p2@example.com", "Partner Two", admin_token)

    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]
    p1_token = partner1["tokens"]["access_token"]
    p2_token = partner2["tokens"]["access_token"]

    rental_id, pass_token, job_id = _setup_delivery_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        partner_token=p1_token,
    )

    # Outsider BOLA protection on REST and WebSocket
    assert (
        client.get(
            f"/api/v1/chat/jobs/{job_id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/api/v1/chat/ws/jobs/{job_id}?token={outsider_token}"
        ):
            pass

    # Owner, Renter, and Assigned Partner receive notification & can chat
    owner_conv = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_conv.status_code == 200
    assert len(owner_conv.json()["quick_replies"]) > 0

    # XSS HTML/script markup MUST be blocked with 422
    xss_blocked = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"body": "<script>alert(1)</script> Arriving in 5 mins!"},
    )
    assert xss_blocked.status_code == 422
    assert xss_blocked.json()["code"] == "UNSAFE_CHAT_CONTENT"

    xss_msg = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"body": "Arriving in 5 mins at main gate!"},
    )
    assert xss_msg.status_code == 201, xss_msg.text
    assert "Arriving in 5 mins" in xss_msg.json()["body"]

    # Handover code sharing attempt in chat MUST be blocked with 422
    leak_msg = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"body": "My handover code is 492817"},
    )
    assert leak_msg.status_code == 422

    # Unread badge increases for renter, read receipt resets unread count to 0
    renter_conv = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    assert renter_conv["unread_count"] >= 1
    assert (
        client.post(
            f"/api/v1/chat/jobs/{job_id}/read",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).status_code
        == 200
    )

    # Report chat + admin transcript scope enforcement
    rep = client.post(
        f"/api/v1/chat/jobs/{job_id}/report",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"message_id": xss_msg.json()["id"], "reason": "Spam check", "block_chat": False},
    )
    assert rep.status_code == 201
    report_id = rep.json()["id"]

    # OPERATIONS admin cannot view private chat transcript
    assert (
        client.post(
            f"/api/v1/admin/chat/reports/{report_id}/transcript",
            headers={"Authorization": f"Bearer {ops_token}"},
            json={"reason": "Want to read customer chat"},
        ).status_code
        == 403
    )
    transcript = client.post(
        f"/api/v1/admin/chat/reports/{report_id}/transcript",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"reason": "Investigating reported spam alert in delivery chat"},
    )
    assert transcript.status_code == 200
    assert len(transcript.json()) >= 1

    # Reassignment revokes old partner's chat access immediately
    job_row = db_session.scalar(select(DeliveryJob).where(DeliveryJob.id == UUID(job_id)))
    assert job_row is not None
    job_row.assigned_partner_id = UUID(partner2["user"]["id"])
    db_session.commit()
    assert (
        client.get(
            f"/api/v1/chat/jobs/{job_id}",
            headers={"Authorization": f"Bearer {p1_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/chat/jobs/{job_id}",
            headers={"Authorization": f"Bearer {p2_token}"},
        ).status_code
        == 200
    )

    # Complete delivery pickup handover + SELF return -> RETURNED, then chat becomes READ_ONLY
    # Mark pickup collection -> transit -> delivered using partner2 & handover codes
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/en-route-pickup",
            headers={"Authorization": f"Bearer {p2_token}"},
        ).status_code
        == 200
    )
    h1 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {p2_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            "delivery_job_id": job_id,
        },
    ).json()
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": h1["handover_code"],
                "delivery_job_id": job_id,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/in-transit",
            headers={"Authorization": f"Bearer {p2_token}"},
        ).status_code
        == 200
    )
    h2 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
            "delivery_job_id": job_id,
        },
    ).json()
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {p2_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
                "handover_code": h2["handover_code"],
                "delivery_job_id": job_id,
            },
        ).status_code
        == 200
    )

    # Chat should now be READ_ONLY; sending new message fails 409
    conv_after = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    assert conv_after["is_read_only"] is True
    assert (
        client.post(
            f"/api/v1/chat/jobs/{job_id}/messages",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={"body": "Late message after delivery"},
        ).status_code
        == 409
    )

    # Complete SELF_RETURN so rental enters RETURNED and allows Owner, Renter & Partner reviews!
    h3 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": pass_token,
        },
    ).json()
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_RETURN.value,
                "handover_code": h3["handover_code"],
                "rental_pass_token": pass_token,
            },
        ).status_code
        == 200
    )

    # Verify rental returned
    assert (
        client.get(
            f"/api/v1/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).json()["status"]
        == RentalStatus.RETURNED.value
    )

    # Renter reviews Partner (target_role=DELIVERY_PARTNER) & Owner
    rev_partner = client.post(
        f"/api/v1/reviews/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "target_role": "DELIVERY_PARTNER",
            "delivery_job_id": job_id,
            "overall_rating": 5,
            "timeliness_rating": 5,
            "professionalism_rating": 5,
            "item_handling_rating": 5,
            "comment": "Arrived right on time and handled the camera carefully.",
        },
    )
    assert rev_partner.status_code == 201, rev_partner.text
    assert rev_partner.json()["reviewee_role"] == "DELIVERY_PARTNER"

    # Duplicate DELIVERY_PARTNER review from same renter blocked (409)
    assert (
        client.post(
            f"/api/v1/reviews/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "target_role": "DELIVERY_PARTNER",
                "delivery_job_id": job_id,
                "overall_rating": 4,
                "comment": "Trying duplicate partner review here",
            },
        ).status_code
        == 409
    )

    # User reviews filter endpoint works for DELIVERY_PARTNER role cleanly
    user_revs = client.get(
        f"/api/v1/reviews/users/{partner2['user']['id']}?subject_role=DELIVERY_PARTNER"
    )
    assert user_revs.status_code == 200
    assert len(user_revs.json()) == 1

    # Partner public profile reflects Partner review stats cleanly
    partner_pub = client.get(f"/api/v1/users/{partner2['user']['id']}/public-profile")
    assert partner_pub.status_code == 200
    assert partner_pub.json()["partner_stats"]["review_count"] == 1
    assert partner_pub.json()["partner_stats"]["average_rating"] == 5.0

    # Notifications arrived safely for renter (never contains secret OTP or handover codes)
    notifs = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {renter_token}"},
    )
    assert notifs.status_code == 200
    assert len(notifs.json()["items"]) >= 1
    assert h2["handover_code"] not in notifs.text
    assert h3["handover_code"] not in notifs.text

    # Retention purge works safely when expiry is in the past
    conv_db = db_session.scalar(
        select(DeliveryConversation).where(DeliveryConversation.delivery_job_id == UUID(job_id))
    )
    assert conv_db is not None
    conv_db.retention_until = datetime.now(UTC) - timedelta(minutes=1)
    notif_db = db_session.scalar(
        select(Notification).where(Notification.user_id == UUID(renter["user"]["id"]))
    )
    if notif_db is not None:
        notif_db.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    purge = client.post(
        "/api/v1/admin/retention/purge",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert purge.status_code == 200
    assert purge.json()["expired_chat_messages_redacted"] >= 1


def test_security_controls_lockout_refresh_reuse_suspension_headers_and_sqli_guards(
    client: TestClient,
    db_session: Session,
) -> None:
    admin = _create_admin(
        db_session,
        email="sec_admin@example.com",
        admin_scope=AdminPermissionScope.SUPER_ADMIN,
    )
    admin_token = _login(client, admin.email, "AdminPass123!")["tokens"]["access_token"]
    alice = _register_user(client, "sec_alice@example.com", "Sec Alice", "+919600001001")
    bob = _register_user(client, "sec_bob@example.com", "Sec Bob", "+919600001002")

    alice_token = alice["tokens"]["access_token"]
    alice_refresh = alice["tokens"]["refresh_token"]
    bob_token = bob["tokens"]["access_token"]

    # Security response headers present on responses + no-store on /auth/me or /users/me
    me_res = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {alice_token}"})
    assert me_res.status_code == 200
    assert me_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert me_res.headers.get("X-Frame-Options") == "DENY"
    assert "no-store" in (me_res.headers.get("Cache-Control") or "")

    # Session listing + IDOR delete protection
    sessions = client.get(
        "/api/v1/auth/sessions", headers={"Authorization": f"Bearer {alice_token}"}
    )
    assert sessions.status_code == 200
    alice_sid = sessions.json()[0]["id"]
    assert (
        client.delete(
            f"/api/v1/auth/sessions/{alice_sid}",
            headers={"Authorization": f"Bearer {bob_token}"},
        ).status_code
        == 404
    )

    # Refresh token rotation + reuse detection revokes session!
    ref1 = client.post("/api/v1/auth/refresh", json={"refresh_token": alice_refresh})
    assert ref1.status_code == 200
    new_access = ref1.json()["tokens"]["access_token"]
    # Replaying old refresh token MUST fail 401 and invalidate rotated session
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": alice_refresh})
    assert replay.status_code == 401
    assert (
        client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {new_access}"}
        ).status_code
        == 401
    )

    # Fresh login -> Change password revokes other sessions
    l1 = _login(client, "sec_alice@example.com", "StrongPass123!")
    l2 = _login(client, "sec_alice@example.com", "StrongPass123!")
    chg = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {l1['tokens']['access_token']}"},
        json={"current_password": "StrongPass123!", "new_password": "NewStrongPass999!"},
    )
    assert chg.status_code == 200
    # Old session l2 is now revoked
    assert (
        client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {l2['tokens']['access_token']}"},
        ).status_code
        == 401
    )
    # Current session l1 still valid until revoked
    assert (
        client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {l1['tokens']['access_token']}"},
        ).status_code
        == 200
    )

    # Admin suspension immediately locks out user & records security event
    susp = client.post(
        f"/api/v1/admin/users/{alice['user']['id']}/suspend",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"suspended": True, "reason": "Confirmed fraud pattern"},
    )
    assert susp.status_code == 200
    assert (
        client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {l1['tokens']['access_token']}"},
        ).status_code
        == 401
    )

    # Brute-force failed login triggers account lockout (429)
    for _ in range(5):
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": "sec_bob@example.com", "password": "WrongPassword123!"},
        )
        assert bad.status_code in (401, 429)
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "sec_bob@example.com", "password": "WrongPassword123!"},
    )
    assert locked.status_code == 429

    # SQL injection query probe safely returns empty / validated response without error
    sqli = client.get("/api/v1/items?search=' OR 1=1 --; DROP TABLE users;")
    assert sqli.status_code == 200

    # Security events + observability metrics available to Super Admin cleanly (with masked IPs)
    events = client.get(
        "/api/v1/admin/security/events",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert events.status_code == 200
    assert len(events.json()) >= 1
    assert "StrongPass123!" not in events.text

    metrics = client.get(
        "/api/v1/admin/observability/metrics",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert metrics.status_code == 200
    assert "http" in metrics.json() and "database" in metrics.json()
    assert "pool" in metrics.json()["database"]

    # Health readiness & liveness
    assert client.get("/api/v1/health/live").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200
