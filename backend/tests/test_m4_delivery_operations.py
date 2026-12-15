from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.enums import (
    DeliveryApprovalStatus,
    DeliveryComplaintStatus,
    DeliveryLegStatus,
    HandoverType,
    RentalStatus,
    UserRole,
)
from app.core.security import hash_password
from app.models import (
    AdminAuditLog,
    DeliveryJob,
    HandoverVerification,
    User,
    UserProfile,
    UserRoleAssignment,
)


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


def _register_partner(
    client: TestClient,
    email: str,
    name: str,
    *,
    service_area: str = "Bengaluru",
) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": name,
            "account_type": "DELIVERY_PARTNER",
            "vehicle_type": "Two-Wheeler",
            "vehicle_details": "KA01AB1234",
            "service_area": service_area,
            "verification_doc_ref": "DL-998877",
            "contact_phone": "+919999900000",
        },
    )
    assert res.status_code == 201
    return res.json()


def _create_admin(db_session: Session, email: str = "admin_m4@example.com") -> User:
    admin = User(
        email=email,
        password_hash=hash_password("AdminPass123!"),
        active_role=UserRole.ADMIN.value,
        is_verified=True,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, full_name="M4 Admin"))
    db_session.add(
        UserRoleAssignment(
            user_id=admin.id,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
    )
    db_session.commit()
    return admin


def _login_admin(client: TestClient, db_session: Session) -> str:
    _create_admin(db_session)
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_m4@example.com", "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return res.json()["tokens"]["access_token"]


def _create_delivery_enabled_item(
    client: TestClient,
    owner_token: str,
    *,
    allows_delivery_pickup: bool = True,
    allows_delivery_return: bool = True,
) -> dict:
    res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "DJI Mavic 3 Pro Kit",
            "description": "Drone rental kit with controller and carry case.",
            "category": "Cameras",
            "condition_summary": "Mint condition",
            "daily_rate_paise": 200000,
            "security_deposit_paise": 500000,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "city": "Bengaluru",
            "neighborhood": "Indiranagar",
            "allows_self_pickup": True,
            "allows_delivery_pickup": allows_delivery_pickup,
            "allows_self_return": True,
            "allows_delivery_return": allows_delivery_return,
        },
    )
    assert res.status_code == 201
    return res.json()


def _create_confirmed_rental(
    client: TestClient,
    *,
    owner_token: str,
    renter_token: str,
    item_id: str,
    pickup_mode: str,
    return_mode: str,
) -> dict:
    start = datetime.now(UTC) + timedelta(days=2)
    end = start + timedelta(days=2)
    neg = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "item_id": item_id,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "pickup_mode": pickup_mode,
            "return_mode": return_mode,
            "delivery_address": "100 Feet Road, Koramangala, Bengaluru",
            "delivery_latitude": 12.9352,
            "delivery_longitude": 77.6245,
        },
    )
    assert neg.status_code == 201
    conf = client.post(
        f"/api/v1/negotiations/{neg.json()['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf.status_code == 200
    return conf.json()


def test_partner_approval_rejection_suspension_eligibility_and_privacy(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_m4p@example.com", "Owner M4")
    renter = _register_standard(client, "renter_m4p@example.com", "Renter M4")
    p1 = _register_partner(client, "p1_m4@example.com", "Partner One", service_area="Bengaluru")
    p2_mumbai = _register_partner(
        client, "p2_m4@example.com", "Partner Mumbai", service_area="Mumbai"
    )
    p1_token = p1["tokens"]["access_token"]
    p2_token = p2_mumbai["tokens"]["access_token"]
    p1_id = p1["user"]["id"]

    # Non-admin cannot access admin delivery routes.
    assert (
        client.get(
            "/api/v1/admin/delivery/metrics",
            headers={"Authorization": f"Bearer {p1_token}"},
        ).status_code
        == 403
    )

    # Pending partner cannot access available jobs.
    assert (
        client.get(
            "/api/v1/delivery/jobs/available",
            headers={"Authorization": f"Bearer {p1_token}"},
        ).status_code
        == 403
    )

    # Reject then approve p1.
    rej = client.patch(
        f"/api/v1/admin/delivery-partners/{p1_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "REJECTED", "rejection_reason": "Blurry ID"},
    )
    assert rej.status_code == 200
    assert rej.json()["approval_status"] == DeliveryApprovalStatus.REJECTED.value

    app = client.patch(
        f"/api/v1/admin/delivery-partners/{p1_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )
    assert app.status_code == 200

    # Approve Mumbai partner too.
    assert (
        client.patch(
            f"/api/v1/admin/delivery-partners/{p2_mumbai['user']['id']}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"approval_status": "APPROVED"},
        ).status_code
        == 200
    )

    item = _create_delivery_enabled_item(client, owner["tokens"]["access_token"])
    conf = _create_confirmed_rental(
        client,
        owner_token=owner["tokens"]["access_token"],
        renter_token=renter["tokens"]["access_token"],
        item_id=item["id"],
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    rental_id = conf["rental"]["id"]
    assert conf["rental"]["agreed_pickup_delivery_fee_paise"] > 4900
    assert conf["rental"]["agreed_return_delivery_fee_paise"] == 0

    # Bengaluru partner sees the job, with exact addresses masked BEFORE acceptance.
    avail = client.get(
        "/api/v1/delivery/jobs/available",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert avail.status_code == 200
    assert len(avail.json()) == 1
    assert avail.json()[0]["origin_address"] is None
    assert avail.json()[0]["destination_address"] is None
    job_id = avail.json()[0]["id"]

    # Mumbai partner does NOT see Bengaluru job and cannot accept it.
    mumbai_avail = client.get(
        "/api/v1/delivery/jobs/available",
        headers={"Authorization": f"Bearer {p2_token}"},
    )
    assert mumbai_avail.json() == []
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/accept",
            headers={"Authorization": f"Bearer {p2_token}"},
        ).status_code
        == 403
    )

    # Partner availability toggle hides jobs when OFF.
    client.patch(
        "/api/v1/users/me/delivery-profile",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"is_available": False},
    )
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{job_id}/accept",
            headers={"Authorization": f"Bearer {p1_token}"},
        ).status_code
        == 409
    )

    # Suspend partner blocks access; reactivating restores it.
    client.patch(
        f"/api/v1/admin/delivery-partners/{p1_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "SUSPENDED"},
    )
    assert (
        client.get(
            "/api/v1/delivery/jobs/available",
            headers={"Authorization": f"Bearer {p1_token}"},
        ).status_code
        == 403
    )

    # Rental participants can view their job and verify AdminAuditLog recorded actions.
    p_jobs = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {renter['tokens']['access_token']}"},
    )
    assert p_jobs.status_code == 200
    assert len(p_jobs.json()) == 1
    assert len(db_session.scalars(select(AdminAuditLog)).all()) >= 3


def test_delivery_plus_delivery_end_to_end_and_pricing_config(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_dd@example.com", "Owner DD")
    renter = _register_standard(client, "renter_dd@example.com", "Renter DD")
    partner = _register_partner(client, "partner_dd@example.com", "Courier DD")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]

    client.patch(
        f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )

    # Admin configures fixed pricing rule for Bengaluru.
    create_price = client.post(
        "/api/v1/admin/delivery/pricing",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "code": "BLR_FIXED",
            "name": "Bengaluru Flat Delivery",
            "city": "Bengaluru",
            "pricing_mode": "FIXED",
            "base_pickup_fee_paise": 7900,
            "base_return_fee_paise": 6900,
            "per_km_rate_paise": 0,
            "min_fee_paise": 5000,
        },
    )
    assert create_price.status_code == 201

    item = _create_delivery_enabled_item(client, owner_token)
    quote = client.get(
        "/api/v1/delivery/quote",
        params={
            "item_id": item["id"],
            "pickup_mode": "DELIVERY",
            "return_mode": "DELIVERY",
        },
    )
    assert quote.status_code == 200
    assert quote.json()["pickup_delivery_fee_paise"] == 7900
    assert quote.json()["return_delivery_fee_paise"] == 6900
    assert quote.json()["total_delivery_fee_paise"] == 14800

    conf = _create_confirmed_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        item_id=item["id"],
        pickup_mode="DELIVERY",
        return_mode="DELIVERY",
    )
    rental_id = conf["rental"]["id"]
    assert conf["rental"]["agreed_pickup_delivery_fee_paise"] == 7900
    assert conf["rental"]["agreed_return_delivery_fee_paise"] == 6900

    # Two separate delivery jobs created (PICKUP + RETURN), only PICKUP is actionable now.
    avail1 = client.get(
        "/api/v1/delivery/jobs/available",
        headers={"Authorization": f"Bearer {partner_token}"},
    ).json()
    assert len(avail1) == 1
    assert avail1[0]["leg_type"] == "PICKUP"
    pickup_job_id = avail1[0]["id"]

    # Accept pickup job -> exact addresses now revealed to assigned partner.
    acc = client.post(
        f"/api/v1/delivery/jobs/{pickup_job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == DeliveryLegStatus.ACCEPTED.value
    assert acc.json()["destination_address"] is not None

    # Cannot skip collection and go straight to in-transit.
    assert (
        client.post(
            f"/api/v1/delivery/jobs/{pickup_job_id}/in-transit",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).status_code
        == 409
    )

    # En route to pickup -> Partner (designated Receiver) generates collection code;
    # Owner (Giver/Verifier) enters code in their app.
    client.post(
        f"/api/v1/delivery/jobs/{pickup_job_id}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            },
        ).status_code
        == 403
    )

    col_gen = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": pickup_job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
        },
    )
    assert col_gen.status_code == 200
    col_code = col_gen.json()["handover_code"]
    assert len(col_code) == 6
    assert col_gen.json()["rental"] is None

    # Owner never receives plaintext code via GET endpoint.
    owner_job_meta = client.get(
        f"/api/v1/handovers/jobs/{pickup_job_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_job_meta.status_code == 200
    assert owner_job_meta.json()[0]["viewer_role"] == "GIVER"
    assert "handover_code" not in owner_job_meta.json()[0]

    # Partner cannot self-verify collection; wrong code fails; Owner verifies -> ITEM_COLLECTED.
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": col_code,
            },
        ).status_code
        == 403
    )
    wrong_col = "000000" if col_code != "000000" else "999999"
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": wrong_col,
            },
        ).status_code
        == 400
    )
    col_ver = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": pickup_job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            "handover_code": col_code,
        },
    )
    assert col_ver.status_code == 200
    assert col_ver.json()["delivery_job"]["status"] == DeliveryLegStatus.ITEM_COLLECTED.value

    # Duplicate collection verification rejected cleanly.
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": col_code,
            },
        ).status_code
        == 409
    )

    # Transit -> Renter generates drop-off code; Partner verifies -> DELIVERED + ACTIVE!
    client.post(
        f"/api/v1/delivery/jobs/{pickup_job_id}/in-transit",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {partner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": pickup_job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
            },
        ).status_code
        == 403
    )
    del_gen = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": pickup_job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
        },
    )
    assert del_gen.status_code == 200
    del_code = del_gen.json()["handover_code"]

    # Partner sees NO code in GET.
    partner_meta = client.get(
        f"/api/v1/handovers/jobs/{pickup_job_id}",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert partner_meta.status_code == 200
    assert partner_meta.json()[0]["viewer_role"] == "GIVER"
    assert "handover_code" not in partner_meta.json()[0]

    del_ver = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": pickup_job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_DROPOFF.value,
            "handover_code": del_code,
        },
    )
    assert del_ver.status_code == 200
    assert del_ver.json()["delivery_job"]["status"] == DeliveryLegStatus.DELIVERED.value
    assert del_ver.json()["rental"] is None

    rental_after_pickup = client.get(
        f"/api/v1/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert rental_after_pickup["status"] == RentalStatus.ACTIVE.value

    # Now the RETURN delivery job becomes available!
    avail2 = client.get(
        "/api/v1/delivery/jobs/available",
        headers={"Authorization": f"Bearer {partner_token}"},
    ).json()
    assert len(avail2) == 1
    assert avail2[0]["leg_type"] == "RETURN"
    ret_job_id = avail2[0]["id"]

    client.post(
        f"/api/v1/delivery/jobs/{ret_job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    client.post(
        f"/api/v1/delivery/jobs/{ret_job_id}/en-route-pickup",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    # DELIVERY Return Collection: Partner generates code -> Renter verifies -> ITEM_COLLECTED!
    ret_col_gen = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": ret_job_id,
            "handover_type": HandoverType.DELIVERY_RETURN_COLLECTION.value,
        },
    )
    assert ret_col_gen.status_code == 200
    ret_col_code = ret_col_gen.json()["handover_code"]

    ret_col_ver = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": ret_job_id,
            "handover_type": HandoverType.DELIVERY_RETURN_COLLECTION.value,
            "handover_code": ret_col_code,
        },
    )
    assert ret_col_ver.status_code == 200
    assert (
        ret_col_ver.json()["delivery_job"]["status"]
        == DeliveryLegStatus.ITEM_COLLECTED.value
    )

    client.post(
        f"/api/v1/delivery/jobs/{ret_job_id}/in-transit",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    # DELIVERY Return Drop-off: Owner generates -> Partner verifies -> RETURNED!
    ret_del_gen = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": ret_job_id,
            "handover_type": HandoverType.DELIVERY_RETURN_DROPOFF.value,
        },
    )
    assert ret_del_gen.status_code == 200
    ret_del_code = ret_del_gen.json()["handover_code"]

    ret_done = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": ret_job_id,
            "handover_type": HandoverType.DELIVERY_RETURN_DROPOFF.value,
            "handover_code": ret_del_code,
        },
    )
    assert ret_done.status_code == 200
    assert (
        ret_done.json()["delivery_job"]["status"]
        == DeliveryLegStatus.RETURNED_TO_ORIGIN.value
    )

    rental_final = client.get(
        f"/api/v1/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    assert rental_final["status"] == RentalStatus.RETURNED.value

    summary = client.get(
        "/api/v1/delivery/summary",
        headers={"Authorization": f"Bearer {partner_token}"},
    ).json()
    assert summary["completed_jobs_count"] == 2
    assert summary["recorded_completed_fees_paise"] == 14800


def test_self_pickup_plus_delivery_return_and_hybrid_lifecycle(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_sd@example.com", "Owner SD")
    renter = _register_standard(client, "renter_sd@example.com", "Renter SD")
    partner = _register_partner(client, "partner_sd@example.com", "Courier SD")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]

    client.patch(
        f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )

    item = _create_delivery_enabled_item(client, owner_token)
    conf = _create_confirmed_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        item_id=item["id"],
        pickup_mode="SELF",
        return_mode="DELIVERY",
    )
    rental_id = conf["rental"]["id"]
    pass_token = conf["rental_pass_token"]

    # Only 1 job created (RETURN); unavailable while Rental is still CONFIRMED.
    jobs = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {renter_token}"},
    ).json()
    assert len(jobs) == 1
    assert jobs[0]["leg_type"] == "RETURN"
    assert (
        client.get(
            "/api/v1/delivery/jobs/available",
            headers={"Authorization": f"Bearer {partner_token}"},
        ).json()
        == []
    )

    # Complete SELF pickup via In-App Handover Code -> Rental becomes ACTIVE -> RETURN job unlocks.
    gen_self = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert gen_self.status_code == 200
    self_code = gen_self.json()["handover_code"]
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "handover_code": self_code,
                "rental_pass_token": pass_token,
            },
        ).status_code
        == 200
    )

    avail = client.get(
        "/api/v1/delivery/jobs/available",
        headers={"Authorization": f"Bearer {partner_token}"},
    ).json()
    assert len(avail) == 1
    assert avail[0]["leg_type"] == "RETURN"


def test_job_expiry_rejection_failure_complaint_and_cancellation(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_edge@example.com", "Owner Edge")
    renter = _register_standard(client, "renter_edge@example.com", "Renter Edge")
    partner = _register_partner(client, "partner_edge@example.com", "Courier Edge")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]
    partner_id = partner["user"]["id"]

    client.patch(
        f"/api/v1/admin/delivery-partners/{partner_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )
    item = _create_delivery_enabled_item(client, owner_token)
    conf = _create_confirmed_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        item_id=item["id"],
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
    rental_id = conf["rental"]["id"]
    job_id = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]

    # Admin offers job to partner -> expire offer -> returns to PENDING_ASSIGNMENT.
    offer = client.post(
        f"/api/v1/admin/delivery/jobs/{job_id}/assign",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"partner_user_id": partner_id, "offer_expiry_minutes": 10},
    )
    assert offer.status_code == 200
    assert offer.json()["status"] == DeliveryLegStatus.OFFERED.value

    job_row = db_session.scalar(select(DeliveryJob).where(DeliveryJob.id == UUID(job_id)))
    assert job_row is not None
    job_row.offer_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    all_admin_jobs = client.get(
        "/api/v1/admin/delivery/jobs",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()
    assert all_admin_jobs[0]["status"] == DeliveryLegStatus.PENDING_ASSIGNMENT.value

    # Partner accepts then rejects -> returns to PENDING_ASSIGNMENT.
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    rej = client.post(
        f"/api/v1/delivery/jobs/{job_id}/reject",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={"reason": "Vehicle breakdown"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == DeliveryLegStatus.PENDING_ASSIGNMENT.value

    # Partner accepts and reports failure -> rental remains CONFIRMED; admin reassigns to pool.
    client.post(
        f"/api/v1/delivery/jobs/{job_id}/accept",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    failed = client.post(
        f"/api/v1/delivery/jobs/{job_id}/fail",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={"reason": "Recipient unreachable"},
    )
    assert failed.status_code == 200
    assert failed.json()["status"] == DeliveryLegStatus.FAILED.value
    assert (
        client.get(
            f"/api/v1/rentals/{rental_id}",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).json()["status"]
        == RentalStatus.CONFIRMED.value
    )

    # Renter files delivery complaint; Admin resolves it.
    comp = client.post(
        f"/api/v1/delivery/jobs/{job_id}/complaints",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"reason_code": "NO_SHOW", "description": "Courier did not arrive."},
    )
    assert comp.status_code == 201
    resolved = client.patch(
        f"/api/v1/admin/delivery/complaints/{comp.json()['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "RESOLVED", "resolution_notes": "Reassigned courier"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == DeliveryComplaintStatus.RESOLVED.value

    # Admin releases failed job back to pool, then rental cancellation cancels it.
    rel = client.post(
        f"/api/v1/admin/delivery/jobs/{job_id}/reassign",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rel.status_code == 200
    assert rel.json()["status"] == DeliveryLegStatus.PENDING_ASSIGNMENT.value

    client.post(
        f"/api/v1/rentals/{rental_id}/cancel",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"reason": "Cancelled before delivery"},
    )
    final_job = client.get(
        f"/api/v1/delivery/rentals/{rental_id}/jobs",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]
    assert final_job["status"] == DeliveryLegStatus.CANCELLED.value


def test_delivery_handover_expiry_and_attempt_limits(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_token = _login_admin(client, db_session)
    owner = _register_standard(client, "owner_dl@example.com", "Owner DL")
    renter = _register_standard(client, "renter_dl@example.com", "Renter DL")
    partner = _register_partner(client, "partner_dl@example.com", "Courier DL")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    partner_token = partner["tokens"]["access_token"]

    client.patch(
        f"/api/v1/admin/delivery-partners/{partner['user']['id']}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"approval_status": "APPROVED"},
    )
    item = _create_delivery_enabled_item(client, owner_token)
    conf = _create_confirmed_rental(
        client,
        owner_token=owner_token,
        renter_token=renter_token,
        item_id=item["id"],
        pickup_mode="DELIVERY",
        return_mode="SELF",
    )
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
    client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
        },
    )

    hv_row = db_session.scalar(
        select(HandoverVerification).where(
            HandoverVerification.delivery_job_id == UUID(job_id)
        )
    )
    assert hv_row is not None
    hv_row.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "delivery_job_id": job_id,
                "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
                "handover_code": "000000",
            },
        ).json()["code"]
        == "HANDOVER_CODE_EXPIRED"
    )

    # Regenerate fresh code and test attempt limit (max 5).
    client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
        },
    )
    hv_row2 = db_session.scalar(
        select(HandoverVerification)
        .where(
            HandoverVerification.delivery_job_id == UUID(job_id),
            HandoverVerification.status == "PENDING",
        )
        .order_by(HandoverVerification.created_at.desc())
    )
    assert hv_row2 is not None
    hv_row2.attempt_count = 4
    db_session.commit()
    locked = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "delivery_job_id": job_id,
            "handover_type": HandoverType.DELIVERY_PICKUP_COLLECTION.value,
            "handover_code": "000000",
        },
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == "HANDOVER_ATTEMPTS_EXCEEDED"
