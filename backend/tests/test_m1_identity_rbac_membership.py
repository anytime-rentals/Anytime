from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.enums import DeliveryApprovalStatus, SubscriptionStatus, UserRole
from app.core.security import create_access_token, hash_password
from app.models import (
    AuthSession,
    MembershipPlan,
    PasswordResetToken,
    User,
    UserMembership,
    UserProfile,
    UserRoleAssignment,
)
from app.modules.auth.service import create_password_reset_token
from app.schemas import PasswordResetRequest


def _register_standard_user(
    client: TestClient,
    email: str = "alex@example.com",
    password: str = "StrongPass123!",
    full_name: str = "Alex Renter",
) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "city": "Bengaluru",
        },
    )
    assert response.status_code == 201
    return response.json()


def _create_admin_user(db_session: Session, email: str = "admin@example.com") -> User:
    admin = User(
        email=email,
        password_hash=hash_password("AdminPass123!"),
        active_role=UserRole.ADMIN.value,
        is_verified=True,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, full_name="Platform Admin"))
    db_session.add(
        UserRoleAssignment(
            user_id=admin.id,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
    )
    db_session.commit()
    return admin


def test_registration_creates_unified_owner_and_renter_account(
    client: TestClient,
) -> None:
    payload = _register_standard_user(client)
    user = payload["user"]
    assert user["email"] == "alex@example.com"
    assert set(user["roles"]) == {"OWNER", "RENTER"}
    assert user["active_role"] == "RENTER"
    assert payload["tokens"]["access_token"]
    assert payload["tokens"]["refresh_token"]

    # Duplicate registration is rejected cleanly.
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alex@example.com",
            "password": "StrongPass123!",
            "full_name": "Duplicate",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "EMAIL_ALREADY_EXISTS"


def test_public_admin_registration_is_forbidden(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "StrongPass123!",
            "full_name": "Not Admin",
            "account_type": "ADMIN",
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_login_invalid_credentials_and_profile_update(client: TestClient) -> None:
    _register_standard_user(client)

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["code"] == "INVALID_CREDENTIALS"

    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "StrongPass123!"},
    )
    assert good_login.status_code == 200
    token = good_login.json()["tokens"]["access_token"]

    me_res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["profile"]["full_name"] == "Alex Renter"

    patch_res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"city": "Pune", "bio": "Camera gear owner and weekend renter"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["profile"]["city"] == "Pune"


def test_logout_revokes_access_and_refresh_tokens(client: TestClient) -> None:
    auth_data = _register_standard_user(client)
    access_token = auth_data["tokens"]["access_token"]
    refresh_token = auth_data["tokens"]["refresh_token"]

    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"all_sessions": False},
    )
    assert logout_res.status_code == 204

    me_after_logout = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_after_logout.status_code == 401
    assert me_after_logout.json()["code"] == "SESSION_REVOKED"

    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_after_logout.status_code == 401
    assert refresh_after_logout.json()["code"] == "SESSION_REVOKED"


def test_token_expiry_and_session_expiry(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    auth_data = _register_standard_user(client)
    user_id = UUID(auth_data["user"]["id"])
    session_id = UUID(auth_data["tokens"]["session_id"])
    refresh_token = auth_data["tokens"]["refresh_token"]

    expired_jwt, _ = create_access_token(
        user_id=user_id,
        session_id=session_id,
        active_role="RENTER",
        roles=["OWNER", "RENTER"],
        settings=test_settings,
        expires_delta=timedelta(seconds=-10),
    )
    expired_res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {expired_jwt}"},
    )
    assert expired_res.status_code == 401
    assert expired_res.json()["code"] == "TOKEN_EXPIRED"

    # Simulate session expiry in database and verify refresh fails.
    sess = db_session.scalar(select(AuthSession).where(AuthSession.id == session_id))
    assert sess is not None
    sess.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    refresh_res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 401
    assert refresh_res.json()["code"] == "SESSION_EXPIRED"


def test_role_switching_and_unauthorized_access(client: TestClient) -> None:
    unauth = client.get("/api/v1/users/me")
    assert unauth.status_code == 401

    auth_data = _register_standard_user(client)
    token = auth_data["tokens"]["access_token"]

    switch_owner = client.post(
        "/api/v1/users/me/switch-role",
        headers={"Authorization": f"Bearer {token}"},
        json={"target_role": "OWNER"},
    )
    assert switch_owner.status_code == 200
    assert switch_owner.json()["user"]["active_role"] == "OWNER"
    new_token = switch_owner.json()["tokens"]["access_token"]

    switch_admin = client.post(
        "/api/v1/users/me/switch-role",
        headers={"Authorization": f"Bearer {new_token}"},
        json={"target_role": "ADMIN"},
    )
    assert switch_admin.status_code == 403
    assert switch_admin.json()["code"] == "FORBIDDEN"


def test_password_reset_flow_updates_password_and_revokes_sessions(
    client: TestClient,
    db_session: Session,
) -> None:
    auth_data = _register_standard_user(client)
    old_token = auth_data["tokens"]["access_token"]

    raw_reset_token = create_password_reset_token(
        db_session,
        payload=PasswordResetRequest(email="alex@example.com"),
    )
    assert raw_reset_token is not None

    confirm_res = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_reset_token, "new_password": "NewStrongPassword9!"},
    )
    assert confirm_res.status_code == 200

    # Existing session is revoked after password change.
    old_me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert old_me.status_code == 401

    # Old password fails, new password succeeds.
    old_pw_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "StrongPass123!"},
    )
    assert old_pw_login.status_code == 401

    new_pw_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "NewStrongPassword9!"},
    )
    assert new_pw_login.status_code == 200

    # Reset token cannot be reused.
    reuse_res = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_reset_token, "new_password": "AnotherPassword123!"},
    )
    assert reuse_res.status_code == 400
    assert db_session.scalar(select(PasswordResetToken)) is not None


def test_admin_authorization_and_delivery_partner_approval(
    client: TestClient,
    db_session: Session,
) -> None:
    standard = _register_standard_user(client)
    standard_token = standard["tokens"]["access_token"]

    # Non-admin blocked from admin endpoints.
    denied = client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {standard_token}"},
    )
    assert denied.status_code == 403

    # Delivery partner registers with PENDING status.
    partner_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "rider@example.com",
            "password": "PartnerPass123!",
            "full_name": "Sam Rider",
            "account_type": "DELIVERY_PARTNER",
            "vehicle_type": "Scooter",
            "service_area": "Indiranagar",
        },
    )
    assert partner_res.status_code == 201
    partner_id = partner_res.json()["user"]["id"]
    assert (
        partner_res.json()["user"]["delivery_partner_profile"]["approval_status"]
        == DeliveryApprovalStatus.PENDING.value
    )

    # Admin provisions via internal seed/CLI and logs in.
    _create_admin_user(db_session)
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["tokens"]["access_token"]

    overview_res = client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert overview_res.status_code == 200
    assert overview_res.json()["pending_delivery_partners"] == 1

    approve_res = client.patch(
        f"/api/v1/admin/delivery-partners/{partner_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["approval_status"] == "APPROVED"


def test_membership_plans_activation_and_expiry(
    client: TestClient,
    db_session: Session,
) -> None:
    plans_res = client.get("/api/v1/memberships/plans")
    assert plans_res.status_code == 200
    plans = plans_res.json()
    assert len(plans) == 6
    by_code = {p["code"]: p for p in plans}
    assert by_code["OWNER_FREE"]["monthly_price_paise"] == 0
    assert by_code["OWNER_PLUS"]["monthly_price_paise"] == 9900
    assert by_code["OWNER_PRO"]["monthly_price_paise"] == 24900
    assert by_code["RENTER_BASIC"]["monthly_price_paise"] == 0
    assert by_code["RENTER_PLUS"]["monthly_price_paise"] == 4900
    assert by_code["RENTER_PRO"]["monthly_price_paise"] == 9900

    auth_data = _register_standard_user(client)
    token = auth_data["tokens"]["access_token"]

    # Default plans assigned on registration.
    initial_my = client.get(
        "/api/v1/memberships/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert initial_my.status_code == 200
    assert initial_my.json()["entitlements_by_scope"]["OWNER"]["plan_code"] == "OWNER_FREE"
    assert initial_my.json()["entitlements_by_scope"]["RENTER"]["plan_code"] == "RENTER_BASIC"

    # Subscribe to Owner Plus (₹99/month).
    sub_res = client.post(
        "/api/v1/memberships/subscribe",
        headers={"Authorization": f"Bearer {token}"},
        json={"plan_id": by_code["OWNER_PLUS"]["id"]},
    )
    assert sub_res.status_code == 200
    sub_id = UUID(sub_res.json()["id"])
    assert sub_res.json()["status"] == "ACTIVE"
    assert sub_res.json()["plan"]["code"] == "OWNER_PLUS"

    active_my = client.get(
        "/api/v1/memberships/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert active_my.json()["entitlements_by_scope"]["OWNER"]["plan_code"] == "OWNER_PLUS"
    assert (
        active_my.json()["entitlements_by_scope"]["OWNER"]["entitlements"][
            "max_active_listings"
        ]
        == 15
    )

    # Simulate subscription expiry and verify status transitions to EXPIRED.
    sub_row = db_session.scalar(select(UserMembership).where(UserMembership.id == sub_id))
    assert sub_row is not None
    sub_row.ends_at = datetime.now(UTC) - timedelta(days=1)
    db_session.commit()

    after_expiry = client.get(
        "/api/v1/memberships/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert after_expiry.status_code == 200
    expired_sub = next(
        s for s in after_expiry.json()["subscriptions"] if s["id"] == str(sub_id)
    )
    assert expired_sub["status"] == SubscriptionStatus.EXPIRED.value
    # Falls back to DB default Owner Free entitlements after expiry.
    assert (
        after_expiry.json()["entitlements_by_scope"]["OWNER"]["plan_code"]
        == "OWNER_FREE"
    )


def test_alembic_upgrade_and_downgrade_migrations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "migration_roundtrip.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))

    try:
        command.upgrade(alembic_cfg, "head")
        engine = create_engine(db_url, future=True)
        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "user_profiles",
            "user_roles",
            "delivery_partner_profiles",
            "auth_otps",
            "auth_sessions",
            "password_reset_tokens",
            "membership_plans",
            "user_memberships",
            "items",
            "item_media",
            "item_availability_blocks",
            "rental_negotiations",
            "negotiation_offers",
            "negotiation_messages",
            "rentals",
            "rental_passes",
            "rental_otps",
            "rental_events",
            "delivery_pricing_configs",
            "delivery_jobs",
            "delivery_job_otps",
            "delivery_job_events",
            "delivery_complaints",
            "admin_audit_logs",
            "handover_verifications",
            "evidence_requirement_configs",
            "rental_evidence_checkpoints",
            "rental_evidence",
            "rental_reviews",
            "review_reports",
            "rental_disputes",
            "dispute_messages",
            "dispute_evidence",
            "dispute_events",
        }.issubset(tables)

        with Session(engine) as session:
            assert len(session.scalars(select(MembershipPlan)).all()) == 6
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine_after = create_engine(db_url, future=True)
        tables_after = set(inspect(engine_after).get_table_names())
        assert "users" not in tables_after
        assert "membership_plans" not in tables_after
        assert "items" not in tables_after
        assert "rentals" not in tables_after
        assert "delivery_jobs" not in tables_after
        assert "handover_verifications" not in tables_after
        assert "auth_otps" not in tables_after
        assert "rental_evidence_checkpoints" not in tables_after
        assert "rental_disputes" not in tables_after
        engine_after.dispose()
    finally:
        get_settings.cache_clear()


def test_registration_and_login_otp_remain_strictly_auth_scoped(
    client: TestClient,
    test_settings: Settings,
) -> None:
    test_settings.expose_dev_otp = True
    try:
        reg = _register_standard_user(client, email="auth_otp_user@example.com")
        assert reg["user"]["is_verified"] is False

        # Reject non-auth OTP purposes cleanly at schema validation.
        bad_purpose = client.post(
            "/api/v1/auth/otp/request",
            json={"email": "auth_otp_user@example.com", "purpose": "SELF_PICKUP"},
        )
        assert bad_purpose.status_code == 422

        req_reg = client.post(
            "/api/v1/auth/otp/request",
            json={
                "email": "auth_otp_user@example.com",
                "purpose": "REGISTRATION_VERIFICATION",
            },
        )
        assert req_reg.status_code == 200
        reg_otp = req_reg.json()["dev_otp"]
        assert len(reg_otp) == 6

        ver_reg = client.post(
            "/api/v1/auth/otp/verify",
            json={
                "email": "auth_otp_user@example.com",
                "purpose": "REGISTRATION_VERIFICATION",
                "otp": reg_otp,
            },
        )
        assert ver_reg.status_code == 200
        assert ver_reg.json()["verified"] is True
        assert ver_reg.json()["user"]["is_verified"] is True

        req_login = client.post(
            "/api/v1/auth/otp/request",
            json={
                "email": "auth_otp_user@example.com",
                "purpose": "LOGIN_VERIFICATION",
            },
        )
        assert req_login.status_code == 200
        login_otp = req_login.json()["dev_otp"]

        ver_login = client.post(
            "/api/v1/auth/otp/verify",
            json={
                "email": "auth_otp_user@example.com",
                "purpose": "LOGIN_VERIFICATION",
                "otp": login_otp,
            },
        )
        assert ver_login.status_code == 200
        assert ver_login.json()["verified"] is True
        assert ver_login.json()["tokens"]["access_token"]
    finally:
        test_settings.expose_dev_otp = False
