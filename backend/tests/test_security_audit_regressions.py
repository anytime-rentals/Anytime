"""Targeted security audit regression tests for Anytime."""

from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from PIL import ExifTags, Image
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.core.enums import AdminPermissionScope, DeliveryApprovalStatus, UserRole
from app.core.security import hash_password
from app.models import DeliveryJob, User, UserProfile, UserRoleAssignment


def _make_jpeg_with_gps_exif() -> bytes:
    """Create a real JPEG containing GPS and camera EXIF metadata."""
    img = Image.new("RGB", (64, 64), color=(245, 197, 66))
    exif = Image.Exif()
    exif[0x010F] = "TestPhoneMaker"
    exif[0x0110] = "Model-Z"
    exif[0x0131] = "CameraFirmware 1.0"
    exif[ExifTags.Base.GPSInfo] = {
        1: "N",
        2: (12.0, 58.0, 18.0),
        3: "E",
        4: (77.0, 35.0, 40.0),
    }
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    raw = buf.getvalue()
    # Sanity check that EXIF + GPS IFD actually exist in the fixture payload.
    with Image.open(io.BytesIO(raw)) as check:
        parsed_exif = check.getexif()
        assert 0x010F in parsed_exif
        assert ExifTags.Base.GPSInfo in parsed_exif
    return raw


def _create_admin(
    db_session: Session,
    *,
    email: str,
    scope: AdminPermissionScope = AdminPermissionScope.SUPER_ADMIN,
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
    db_session.add(UserProfile(user_id=admin.id, full_name=f"Admin {scope.value}"))
    db_session.add(
        UserRoleAssignment(
            user_id=admin.id,
            role=UserRole.ADMIN.value,
            admin_scope=scope.value,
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
            "vehicle_details": "KA01AUD1234",
            "service_area": "Bengaluru",
            "verification_doc_ref": "DL-AUDIT-001",
            "contact_phone": "+919900112299",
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


def _setup_confirmed_delivery_job(
    client: TestClient,
    *,
    owner_token: str,
    renter_token: str,
) -> tuple[str, str]:
    item_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Audit Mirrorless Camera",
            "description": "Mirrorless camera body for audit security testing.",
            "category": "Cameras",
            "condition_summary": "Mint",
            "daily_rate_paise": 120000,
            "security_deposit_paise": 300000,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "city": "Bengaluru",
            "pickup_address": "Private Owner House 9, Indiranagar",
            "allows_self_pickup": True,
            "allows_delivery_pickup": True,
            "allows_self_return": True,
            "allows_delivery_return": False,
        },
    )
    assert item_res.status_code == 201, item_res.text
    item_id = item_res.json()["id"]

    start = datetime.now(UTC) + timedelta(days=3)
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
            "delivery_address": "HSR Sector 2",
            "delivery_latitude": 12.9121,
            "delivery_longitude": 77.6446,
        },
    )
    assert neg.status_code == 201, neg.text
    neg_id = neg.json()["id"]

    conf = client.post(
        f"/api/v1/negotiations/{neg_id}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf.status_code == 200, conf.text
    rental_id = conf.json()["rental"]["id"]

    jobs = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert jobs.status_code == 200, jobs.text
    return rental_id, jobs.json()[0]["id"]


def test_exif_gps_stripped_from_avatar_and_listing_photos_and_avatar_url_protected(
    client: TestClient,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    owner = _register_user(client, "exif_owner@example.com", "Exif Owner", "+919876511101")
    owner_token = owner["tokens"]["access_token"]

    # Mass-assignment / external tracking pixel via PATCH /users/me must be ignored
    patch_res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "display_name": "Clean Owner",
            "avatar_url": "https://attacker.example/tracker.png",
            "avatar_thumb_url": "https://attacker.example/thumb.png",
        },
    )
    assert patch_res.status_code == 200, patch_res.text
    assert patch_res.json()["profile"]["display_name"] == "Clean Owner"
    assert patch_res.json()["profile"]["avatar_url"] is None
    assert patch_res.json()["profile"]["avatar_thumb_url"] is None

    jpeg_with_gps = _make_jpeg_with_gps_exif()

    # Upload avatar and ensure stored full-size & thumbnail strip all EXIF/GPS metadata
    av_res = client.post(
        "/api/v1/users/me/avatar",
        headers={"Authorization": f"Bearer {owner_token}", "Content-Type": "image/jpeg"},
        content=jpeg_with_gps,
    )
    assert av_res.status_code == 201, av_res.text
    for key in ("avatar_url", "avatar_thumb_url"):
        fetched = client.get(av_res.json()[key])
        assert fetched.status_code == 200
        with Image.open(io.BytesIO(fetched.content)) as stored:
            assert len(stored.getexif()) == 0
            assert ExifTags.Base.GPSInfo not in stored.getexif()

    # Upload listing photo and ensure stored image + thumbnail strip EXIF/GPS metadata
    item_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Listing EXIF Item",
            "description": "Item used to confirm EXIF stripping on listing photos.",
            "category": "Electronics",
            "condition_summary": "Good",
            "daily_rate_paise": 50000,
            "security_deposit_paise": 100000,
            "latitude": 12.97,
            "longitude": 77.59,
            "city": "Bengaluru",
            "pickup_address": "Hidden St 4",
            "allows_self_pickup": True,
            "allows_delivery_pickup": False,
            "allows_self_return": True,
            "allows_delivery_return": False,
        },
    )
    assert item_res.status_code == 201, item_res.text
    item_id = item_res.json()["id"]

    photo_res = client.post(
        "/api/v1/items/media/upload",
        headers={"Authorization": f"Bearer {owner_token}", "Content-Type": "image/jpeg"},
        content=jpeg_with_gps,
    )
    assert photo_res.status_code == 201, photo_res.text
    attach_res = client.post(
        f"/api/v1/items/{item_id}/media",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"media_type": "IMAGE", "media_url": photo_res.json()["media_url"]},
    )
    assert attach_res.status_code == 201, attach_res.text
    fetched_listing_photo = client.get(photo_res.json()["media_url"])
    assert fetched_listing_photo.status_code == 200
    with Image.open(io.BytesIO(fetched_listing_photo.content)) as stored_item_img:
        assert len(stored_item_img.getexif()) == 0
        assert ExifTags.Base.GPSInfo not in stored_item_img.getexif()


def test_public_profile_cache_invalidated_immediately_on_suspension(
    client: TestClient,
    db_session: Session,
) -> None:
    _create_admin(
        db_session,
        email="cache_admin@example.com",
        scope=AdminPermissionScope.SUPER_ADMIN,
    )
    admin_token = _login(client, "cache_admin@example.com", "AdminPass123!")[
        "tokens"
    ]["access_token"]
    target = _register_user(client, "cached_user@example.com", "Cached User", "+919876511102")
    target_id = target["user"]["id"]

    # Populate Redis/fallback public profile cache
    pub1 = client.get(f"/api/v1/users/{target_id}/public-profile")
    assert pub1.status_code == 200, pub1.text
    assert pub1.json()["display_name"] == "Cached User"

    # Suspend user -> cached public profile must vanish immediately
    susp = client.post(
        f"/api/v1/admin/users/{target_id}/suspend",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"suspended": True, "reason": "Verified policy abuse audit check"},
    )
    assert susp.status_code == 200, susp.text

    pub2 = client.get(f"/api/v1/users/{target_id}/public-profile")
    assert pub2.status_code == 404, pub2.text


def test_chat_lifecycle_sanitization_sync_ws_broadcast_and_reassignment_revocation(
    client: TestClient,
    db_session: Session,
) -> None:
    _create_admin(
        db_session,
        email="chat_admin@example.com",
        scope=AdminPermissionScope.SUPER_ADMIN,
    )
    admin_token = _login(client, "chat_admin@example.com", "AdminPass123!")[
        "tokens"
    ]["access_token"]
    owner = _register_user(client, "chat_owner@example.com", "Chat Owner", "+919876511103")
    renter = _register_user(client, "chat_renter@example.com", "Chat Renter", "+919876511104")
    partner1 = _register_partner(client, "chat_partner1@example.com", "Partner One", admin_token)
    partner2 = _register_partner(client, "chat_partner2@example.com", "Partner Two", admin_token)

    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    p1_token = partner1["tokens"]["access_token"]
    p2_token = partner2["tokens"]["access_token"]

    _, job_id = _setup_confirmed_delivery_job(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
    )

    # 1. Pre-assignment: chat must NOT be active before a partner accepts
    pre = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"body": "Anyone assigned yet?"},
    )
    assert pre.status_code in (404, 409), pre.text

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/api/v1/chat/ws/jobs/{job_id}?token={owner_token}"
        ):
            pass

    # 2. Partner 1 accepts job -> chat becomes ACTIVE
    acc = client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert acc.status_code == 200, acc.text

    # Unrelated partner 2 still blocked
    p2_try = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {p2_token}"},
    )
    assert p2_try.status_code == 403

    # 3. XSS / URI / Handover code leak checks
    for unsafe_body in (
        "<img src=x onerror=alert(1)",
        "click javascript:alert(1)",
        "My code: 492817",
        "pin: 991122",
    ):
        bad = client.post(
            f"/api/v1/chat/jobs/{job_id}/messages",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"body": unsafe_body},
        )
        assert bad.status_code == 422, f"Expected 422 for {unsafe_body!r}, got {bad.status_code}"

    # Postal PIN code in address should NOT be false-blocked
    ok_postal = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"body": "Gate near pin code 560038 Indiranagar."},
    )
    assert ok_postal.status_code == 201, ok_postal.text

    # 4. Same-worker sync REST POST -> live WebSocket delivery & live reassignment revocation
    with (
        client.websocket_connect(
            f"/api/v1/chat/ws/jobs/{job_id}?token={owner_token}"
        ) as ws_owner,
        client.websocket_connect(
            f"/api/v1/chat/ws/jobs/{job_id}?token={p1_token}"
        ) as ws_partner,
    ):
        owner_hello = ws_owner.receive_json()
        partner_hello = ws_partner.receive_json()
        assert owner_hello["type"] == "chat_snapshot"
        assert partner_hello["type"] == "chat_snapshot"

        # Sync route handler runs in AnyIO worker thread: both sockets must receive immediately
        sent = client.post(
            f"/api/v1/chat/jobs/{job_id}/messages",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"body": "Sync thread broadcast test."},
        )
        assert sent.status_code == 201, sent.text

        ev_owner = ws_owner.receive_json()
        ev_partner = ws_partner.receive_json()
        assert ev_owner["type"] == "chat_message"
        assert ev_partner["type"] == "chat_message"
        assert ev_partner["message"]["body"] == "Sync thread broadcast test."

        # Release job back to pool -> Partner 1 WS must be revoked immediately
        rel = client.post(
            f"/api/v1/admin/delivery/jobs/{job_id}/reassign",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"partner_id": None, "reason": "Audit reassignment test"},
        )
        assert rel.status_code == 200, rel.text

        revoke_ev = ws_partner.receive_json()
        assert revoke_ev["type"] == "chat_access_revoked"
        with pytest.raises(WebSocketDisconnect) as close_exc:
            ws_partner.receive_json()
        assert close_exc.value.code == 4403

    # Partner 1 HTTP access is blocked while conversation is revoked, and 403 once reassigned
    p1_after = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert p1_after.status_code in (403, 409)

    # Re-accept by Partner 2 -> complete delivery -> chat transitions to READ_ONLY
    acc2 = client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {p2_token}"},
    )
    assert acc2.status_code == 200, acc2.text

    p1_after_reassign = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert p1_after_reassign.status_code == 403
    job_row = db_session.scalar(select(DeliveryJob).where(DeliveryJob.id == UUID(job_id)))
    assert job_row is not None
    job_row.status = "DELIVERED"
    db_session.commit()

    read_after = client.get(
        f"/api/v1/chat/jobs/{job_id}",
        headers={"Authorization": f"Bearer {p2_token}"},
    )
    assert read_after.status_code == 200
    assert read_after.json()["status"] == "READ_ONLY"
    post_after = client.post(
        f"/api/v1/chat/jobs/{job_id}/messages",
        headers={"Authorization": f"Bearer {p2_token}"},
        json={"body": "Too late"},
    )
    assert post_after.status_code == 409


def test_ip_credential_stuffing_password_reset_rate_limit_and_refresh_race(
    client: TestClient,
    test_settings: Settings,
) -> None:
    test_settings.login_rate_limit_per_minute = 3
    test_settings.auth_rate_limit_per_minute = 3

    user = _register_user(client, "race_user@example.com", "Race User", "+919876511105")
    refresh_tok = user["tokens"]["refresh_token"]

    # IP-wide login cap across distinct emails (limit = max(3*2, 3*2) = 6)
    statuses: list[int] = []
    for i in range(8):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": f"spray_{i}@example.com", "password": "WrongPassword123!"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses, statuses

    # Password reset request flooding limit (limit = max(3, 5) = 5)
    pw_statuses: list[int] = []
    for i in range(7):
        r = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": f"reset_spray_{i}@example.com"},
        )
        pw_statuses.append(r.status_code)
    assert 429 in pw_statuses, pw_statuses

    # Concurrent refresh rotation race: exactly 1 succeeds (or clean rotation) and stale token fails
    def _do_refresh() -> int:
        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _do_refresh(), range(2)))
    assert 200 in results
    # Replay of the original refresh token MUST fail cleanly
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert replay.status_code == 401


def test_admin_permission_scopes_and_mandatory_audit_justifications(
    client: TestClient,
    db_session: Session,
) -> None:
    _create_admin(
        db_session,
        email="ops_only@example.com",
        scope=AdminPermissionScope.OPERATIONS,
    )
    _create_admin(
        db_session,
        email="trust_mod@example.com",
        scope=AdminPermissionScope.TRUST_MODERATOR,
    )
    _create_admin(
        db_session,
        email="auditor@example.com",
        scope=AdminPermissionScope.SECURITY_AUDITOR,
    )

    ops_token = _login(client, "ops_only@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]
    trust_token = _login(client, "trust_mod@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]
    audit_token = _login(client, "auditor@example.com", "AdminPass123!")["tokens"][
        "access_token"
    ]

    # OPERATIONS admin must be blocked from PII user list, audit logs, disputes, and KYC
    for path in (
        "/api/v1/admin/users",
        "/api/v1/admin/audit-logs",
        "/api/v1/admin/disputes",
        "/api/v1/admin/verifications",
    ):
        res = client.get(path, headers={"Authorization": f"Bearer {ops_token}"})
        assert (
            res.status_code == 403
        ), f"Expected 403 for OPERATIONS on {path}, got {res.status_code}"

    # OPERATIONS admin still allowed on delivery operations monitoring
    ops_jobs = client.get(
        "/api/v1/admin/delivery/jobs",
        headers={"Authorization": f"Bearer {ops_token}"},
    )
    assert ops_jobs.status_code == 200

    # TRUST_MODERATOR allowed on disputes & users, blocked from audit-logs & retention purge
    disputes_res = client.get(
        "/api/v1/admin/disputes",
        headers={"Authorization": f"Bearer {trust_token}"},
    )
    assert disputes_res.status_code == 200
    audit_denied = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {trust_token}"},
    )
    assert audit_denied.status_code == 403

    # SECURITY_AUDITOR allowed on audit logs
    audit_ok = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {audit_token}"},
    )
    assert audit_ok.status_code == 200

    # Mandatory audit justification validation on suspension (min_length=5)
    victim = _register_user(client, "scope_victim@example.com", "Victim", "+919876511106")
    bad_susp = client.post(
        f"/api/v1/admin/users/{victim['user']['id']}/suspend",
        headers={"Authorization": f"Bearer {trust_token}"},
        json={"suspended": True, "reason": "no"},
    )
    assert bad_susp.status_code == 422
