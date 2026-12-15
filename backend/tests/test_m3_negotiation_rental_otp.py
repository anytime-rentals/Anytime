from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.enums import (
    FulfillmentMode,
    HandoverType,
    HandoverVerificationStatus,
    NegotiationStatus,
    OfferStatus,
    RentalStatus,
)
from app.models import (
    HandoverVerification,
    ItemAvailabilityBlock,
    NegotiationOffer,
    RentalNegotiation,
    RentalPass,
)


def _register_user(client: TestClient, email: str, full_name: str) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": full_name,
            "city": "Bengaluru",
        },
    )
    assert res.status_code == 201
    return res.json()


def _create_listing(
    client: TestClient,
    owner_token: str,
    *,
    allows_delivery_pickup: bool = True,
    allows_delivery_return: bool = True,
    daily_rate_paise: int = 100000,
) -> dict:
    res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "DeWalt Cordless Drill Set",
            "description": "18V brushless drill with two battery packs and bits.",
            "category": "Tools",
            "condition_summary": "Like new, tested before every rental",
            "daily_rate_paise": daily_rate_paise,
            "security_deposit_paise": 250000,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "city": "Bengaluru",
            "allows_self_pickup": True,
            "allows_delivery_pickup": allows_delivery_pickup,
            "allows_self_return": True,
            "allows_delivery_return": allows_delivery_return,
        },
    )
    assert res.status_code == 201
    return res.json()


def _future_window(days_ahead: int = 2, duration_days: int = 2) -> tuple[str, str]:
    start = datetime.now(UTC) + timedelta(days=days_ahead)
    end = start + timedelta(days=duration_days)
    return start.isoformat(), end.isoformat()


def test_negotiation_history_counter_offers_rejection_and_authz(
    client: TestClient,
) -> None:
    owner = _register_user(client, "owner_neg@example.com", "Owner Neg")
    renter = _register_user(client, "renter_neg@example.com", "Renter Neg")
    outsider = _register_user(client, "outsider@example.com", "Outsider")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]

    item = _create_listing(client, owner_token)
    start_iso, end_iso = _future_window()

    # Owner cannot negotiate on own listing.
    self_req = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"item_id": item["id"], "start_at": start_iso, "end_at": end_iso},
    )
    assert self_req.status_code == 400
    assert self_req.json()["code"] == "SELF_NEGOTIATION_FORBIDDEN"

    # Renter initiates request (Offer #1).
    req = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "item_id": item["id"],
            "start_at": start_iso,
            "end_at": end_iso,
            "proposed_daily_rate_paise": 85000,
            "proposed_deposit_paise": 200000,
            "pickup_mode": "SELF",
            "return_mode": "SELF",
            "initial_message": "Can we do ₹850/day for 2 days?",
        },
    )
    assert req.status_code == 201
    neg = req.json()
    neg_id = neg["id"]
    assert neg["status"] == NegotiationStatus.REQUESTED.value
    assert len(neg["offers"]) == 1
    assert neg["offers"][0]["offer_number"] == 1
    assert len(neg["messages"]) == 1

    # Outsider cannot view or modify private negotiation.
    assert (
        client.get(
            f"/api/v1/negotiations/{neg_id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )

    # Renter cannot accept their own pending offer.
    self_accept = client.post(
        f"/api/v1/negotiations/{neg_id}/accept",
        headers={"Authorization": f"Bearer {renter_token}"},
    )
    assert self_accept.status_code == 403
    assert self_accept.json()["code"] == "CANNOT_ACCEPT_OWN_OFFER"

    # Owner sends counter-offer (Offer #2); Offer #1 becomes SUPERSEDED.
    counter = client.post(
        f"/api/v1/negotiations/{neg_id}/counter-offer",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "daily_rate_paise": 90000,
            "security_deposit_paise": 250000,
            "pickup_mode": "SELF",
            "return_mode": "SELF",
            "terms_note": "Includes extra battery",
            "message_text": "Meet at ₹900/day.",
        },
    )
    assert counter.status_code == 200
    c_data = counter.json()
    assert c_data["status"] == NegotiationStatus.NEGOTIATING.value
    assert len(c_data["offers"]) == 2
    assert c_data["offers"][0]["status"] == OfferStatus.SUPERSEDED.value
    assert c_data["offers"][1]["status"] == OfferStatus.PENDING.value
    assert c_data["offers"][1]["daily_rate_paise"] == 90000

    # Message endpoint works for participants.
    msg_res = client.post(
        f"/api/v1/negotiations/{neg_id}/messages",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"message_text": "Sounds fair, let me confirm."},
    )
    assert msg_res.status_code == 201

    # Rejection flow on a second request.
    req2 = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"item_id": item["id"], "start_at": start_iso, "end_at": end_iso},
    )
    assert req2.status_code == 201
    rej = client.post(
        f"/api/v1/negotiations/{req2.json()['id']}/reject",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"reason": "Not available for this rate"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == NegotiationStatus.REJECTED.value


def test_negotiation_and_offer_expiry(client: TestClient, db_session: Session) -> None:
    owner = _register_user(client, "owner_exp@example.com", "Owner Exp")
    renter = _register_user(client, "renter_exp@example.com", "Renter Exp")
    item = _create_listing(client, owner["tokens"]["access_token"])
    start_iso, end_iso = _future_window()

    req = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter['tokens']['access_token']}"},
        json={"item_id": item["id"], "start_at": start_iso, "end_at": end_iso},
    )
    assert req.status_code == 201
    neg_id = UUID(req.json()["id"])

    neg_row = db_session.scalar(
        select(RentalNegotiation).where(RentalNegotiation.id == neg_id)
    )
    assert neg_row is not None
    neg_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    offer_row = db_session.scalar(
        select(NegotiationOffer).where(NegotiationOffer.negotiation_id == neg_id)
    )
    assert offer_row is not None
    offer_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    accept_expired = client.post(
        f"/api/v1/negotiations/{neg_id}/accept",
        headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
    )
    assert accept_expired.status_code == 400
    assert accept_expired.json()["code"] == "OFFER_EXPIRED"


def test_confirmation_immutable_snapshot_locking_conflict_and_cancellation(
    client: TestClient,
    db_session: Session,
) -> None:
    owner = _register_user(client, "owner_conf@example.com", "Owner Conf")
    renter1 = _register_user(client, "renter1_conf@example.com", "Renter One")
    renter2 = _register_user(client, "renter2_conf@example.com", "Renter Two")
    owner_token = owner["tokens"]["access_token"]
    r1_token = renter1["tokens"]["access_token"]
    r2_token = renter2["tokens"]["access_token"]

    item = _create_listing(client, owner_token, daily_rate_paise=100000)
    start_iso, end_iso = _future_window(days_ahead=3, duration_days=2)

    # Two competing negotiations for overlapping dates.
    n1 = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {r1_token}"},
        json={
            "item_id": item["id"],
            "start_at": start_iso,
            "end_at": end_iso,
            "proposed_daily_rate_paise": 90000,
        },
    ).json()
    n2 = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {r2_token}"},
        json={"item_id": item["id"], "start_at": start_iso, "end_at": end_iso},
    ).json()

    # Accept n1 -> creates Rental, Rental ID, Rental Pass, and CONFIRMED_RENTAL block.
    conf1 = client.post(
        f"/api/v1/negotiations/{n1['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf1.status_code == 200
    rental = conf1.json()["rental"]
    rental_id = rental["id"]
    assert rental["rental_code"].startswith("RNT-")
    assert len(rental["rental_code"]) == 14
    assert rental["agreed_daily_rate_paise"] == 90000
    assert rental["agreed_total_rental_paise"] == 180000
    assert conf1.json()["rental_pass_token"].startswith("RPASS.")

    # Duplicate confirmation on n1 is rejected.
    dup_conf = client.post(
        f"/api/v1/negotiations/{n1['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert dup_conf.status_code == 409
    assert dup_conf.json()["code"] == "ALREADY_CONFIRMED"

    # Overlapping negotiation n2 cannot confirm.
    overlap_conf = client.post(
        f"/api/v1/negotiations/{n2['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert overlap_conf.status_code == 409
    assert overlap_conf.json()["code"] == "AVAILABILITY_CONFLICT"

    # Owner changing listing price does NOT mutate confirmed rental snapshot.
    client.patch(
        f"/api/v1/items/{item['id']}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"daily_rate_paise": 300000},
    )
    fetched = client.get(
        f"/api/v1/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {r1_token}"},
    ).json()
    assert fetched["agreed_daily_rate_paise"] == 90000

    # Users cannot manually delete a CONFIRMED_RENTAL availability block.
    block = db_session.scalar(
        select(ItemAvailabilityBlock).where(
            ItemAvailabilityBlock.rental_id == UUID(rental_id)
        )
    )
    assert block is not None
    del_block = client.delete(
        f"/api/v1/items/{item['id']}/availability-blocks/{block.id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert del_block.status_code == 403

    # Cancelling rental releases the block & revokes Rental Pass.
    cancel_res = client.post(
        f"/api/v1/rentals/{rental_id}/cancel",
        headers={"Authorization": f"Bearer {r1_token}"},
        json={"reason": "Trip postponed"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == RentalStatus.CANCELLED.value
    assert (
        client.get(
            f"/api/v1/rentals/{rental_id}/pass",
            headers={"Authorization": f"Bearer {r1_token}"},
        ).status_code
        == 401
    )

    # Now overlapping negotiation n2 can confirm!
    conf2 = client.post(
        f"/api/v1/negotiations/{n2['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert conf2.status_code == 200


@pytest.mark.parametrize(
    ("pickup_mode", "return_mode"),
    [
        ("SELF", "SELF"),
        ("DELIVERY", "SELF"),
        ("SELF", "DELIVERY"),
        ("DELIVERY", "DELIVERY"),
    ],
)
def test_all_four_pickup_and_return_mode_combinations(
    client: TestClient,
    pickup_mode: str,
    return_mode: str,
) -> None:
    owner = _register_user(
        client, f"owner_{pickup_mode}_{return_mode}@example.com", "Owner"
    )
    renter = _register_user(
        client, f"renter_{pickup_mode}_{return_mode}@example.com", "Renter"
    )
    item = _create_listing(
        client,
        owner["tokens"]["access_token"],
        allows_delivery_pickup=True,
        allows_delivery_return=True,
    )
    start_iso, end_iso = _future_window()

    req = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter['tokens']['access_token']}"},
        json={
            "item_id": item["id"],
            "start_at": start_iso,
            "end_at": end_iso,
            "pickup_mode": pickup_mode,
            "return_mode": return_mode,
        },
    )
    assert req.status_code == 201
    conf = client.post(
        f"/api/v1/negotiations/{req.json()['id']}/accept",
        headers={"Authorization": f"Bearer {owner['tokens']['access_token']}"},
    )
    assert conf.status_code == 200
    assert conf.json()["rental"]["pickup_mode"] == FulfillmentMode(pickup_mode).value
    assert conf.json()["rental"]["return_mode"] == FulfillmentMode(return_mode).value


def test_rental_pass_security_and_self_otp_lifecycle(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    owner = _register_user(client, "owner_otp@example.com", "Owner OTP")
    renter = _register_user(client, "renter_otp@example.com", "Renter OTP")
    outsider = _register_user(client, "outsider_otp@example.com", "Outsider")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]
    outsider_token = outsider["tokens"]["access_token"]

    item = _create_listing(client, owner_token)
    start_iso, end_iso = _future_window()
    neg = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "item_id": item["id"],
            "start_at": start_iso,
            "end_at": end_iso,
            "pickup_mode": "SELF",
            "return_mode": "SELF",
        },
    ).json()
    conf = client.post(
        f"/api/v1/negotiations/{neg['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    rental_id = conf["rental"]["id"]
    pass_token = conf["rental_pass_token"]

    # Non-participant cannot access Rental Pass or rental details.
    assert (
        client.get(
            f"/api/v1/rentals/{rental_id}/pass",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )

    # Invalid Rental Pass rejected.
    bad_pass = client.post(
        f"/api/v1/rentals/{rental_id}/pass/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"rental_pass_token": "RPASS.RNT-INVALID.0000000000000000"},
    )
    assert bad_pass.status_code == 401

    # Valid Rental Pass verified.
    good_pass = client.post(
        f"/api/v1/rentals/{rental_id}/pass/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"rental_pass_token": pass_token},
    )
    assert good_pass.status_code == 200
    assert good_pass.json()["valid"] is True

    # Cannot generate SELF return code before SELF pickup is complete.
    premature_return = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": pass_token,
        },
    )
    assert premature_return.status_code == 409

    # Owner (verifier) and unrelated outsider CANNOT generate SELF pickup handover code.
    outsider = _register_user(client, "outsider_hand@example.com", "Outsider")
    outsider_token = outsider["tokens"]["access_token"]
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "rental_pass_token": pass_token,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
            },
        ).status_code
        == 403
    )

    # Designated receiver (Renter) generates fresh 6-digit In-App Handover Code.
    assert test_settings.expose_dev_otp is False
    gen_pickup = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert gen_pickup.status_code == 200
    gen_pickup_body = gen_pickup.json()
    pickup_code = gen_pickup_body["handover_code"]
    assert len(pickup_code) == 6
    assert pickup_code.isdigit()
    assert gen_pickup_body["verification"]["viewer_role"] == "RECEIVER"
    assert gen_pickup_body["rental"]["status"] == RentalStatus.PICKUP_PENDING.value

    # Verifier (Owner) never sees plaintext handover_code in GET endpoints or DB.
    owner_meta = client.get(
        f"/api/v1/handovers/rentals/{rental_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_meta.status_code == 200
    assert owner_meta.json()[0]["viewer_role"] == "GIVER"
    assert "handover_code" not in owner_meta.json()[0]
    stored_row = db_session.scalar(
        select(HandoverVerification).where(
            HandoverVerification.rental_id == UUID(rental_id),
            HandoverVerification.handover_type == HandoverType.SELF_PICKUP.value,
        )
    )
    assert stored_row is not None
    assert stored_row.code_hash != pickup_code

    # Receiver (Renter) and outsider CANNOT verify pickup code.
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "handover_code": pickup_code,
                "rental_pass_token": pass_token,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "handover_code": pickup_code,
            },
        ).status_code
        == 403
    )

    # Incorrect code fails cleanly and logs HANDOVER_VERIFICATION_FAILED without plaintext code.
    bad_attempt_code = "000000" if pickup_code != "000000" else "999999"
    wrong_code = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": bad_attempt_code,
            "rental_pass_token": pass_token,
        },
    )
    assert wrong_code.status_code == 400
    assert wrong_code.json()["code"] == "INVALID_HANDOVER_CODE"

    # Regenerating a fresh code (allowed once an attempt failed) supersedes old code!
    regen_pickup = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert regen_pickup.status_code == 200
    fresh_pickup_code = regen_pickup.json()["handover_code"]
    if fresh_pickup_code != pickup_code:
        stale_res = client.post(
            "/api/v1/handovers/verify",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_PICKUP.value,
                "handover_code": pickup_code,
                "rental_pass_token": pass_token,
            },
        )
        assert stale_res.status_code == 400

    # Owner enters fresh code in their app -> Rental transitions to ACTIVE!
    verify_pickup = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": fresh_pickup_code,
            "rental_pass_token": pass_token,
        },
    )
    assert verify_pickup.status_code == 200
    assert verify_pickup.json()["rental"]["status"] == RentalStatus.ACTIVE.value
    assert (
        verify_pickup.json()["verification"]["status"]
        == HandoverVerificationStatus.VERIFIED.value
    )

    # Cannot cancel once ACTIVE.
    assert (
        client.post(
            f"/api/v1/rentals/{rental_id}/cancel",
            headers={"Authorization": f"Bearer {renter_token}"},
        ).status_code
        == 409
    )

    # Rotate pass -> old pass becomes invalid, new pass works for SELF return.
    rotated = client.post(
        f"/api/v1/rentals/{rental_id}/pass/rotate",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert rotated.status_code == 200
    new_pass_token = rotated.json()["rental_pass_token"]
    assert new_pass_token != pass_token

    old_pass_attempt = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": pass_token,
        },
    )
    assert old_pass_attempt.status_code == 403

    # Renter cannot generate SELF return code (Owner is designated code recipient).
    assert (
        client.post(
            "/api/v1/handovers/generate",
            headers={"Authorization": f"Bearer {renter_token}"},
            json={
                "rental_id": rental_id,
                "handover_type": HandoverType.SELF_RETURN.value,
                "rental_pass_token": new_pass_token,
            },
        ).status_code
        == 403
    )

    # Owner generates SELF return code; Renter enters it -> RETURNED!
    gen_return = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "rental_pass_token": new_pass_token,
        },
    )
    assert gen_return.status_code == 200
    return_code = gen_return.json()["handover_code"]
    assert gen_return.json()["rental"]["status"] == RentalStatus.RETURN_PENDING.value

    verify_return = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_RETURN.value,
            "handover_code": return_code,
            "rental_pass_token": new_pass_token,
        },
    )
    assert verify_return.status_code == 200
    final_rental = verify_return.json()["rental"]
    assert final_rental["status"] == RentalStatus.RETURNED.value
    assert len(final_rental["events"]) >= 6


def test_handover_code_expiry_attempt_limit_reuse_and_pass_expiry(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    owner = _register_user(client, "owner_lim@example.com", "Owner Lim")
    renter = _register_user(client, "renter_lim@example.com", "Renter Lim")
    owner_token = owner["tokens"]["access_token"]
    renter_token = renter["tokens"]["access_token"]

    item = _create_listing(client, owner_token)
    start_iso, end_iso = _future_window()
    neg = client.post(
        "/api/v1/negotiations",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={"item_id": item["id"], "start_at": start_iso, "end_at": end_iso},
    ).json()
    conf = client.post(
        f"/api/v1/negotiations/{neg['id']}/accept",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    rental_id = conf["rental"]["id"]
    pass_token = conf["rental_pass_token"]

    gen_res = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert gen_res.status_code == 200

    hv_row = db_session.scalar(
        select(HandoverVerification).where(
            HandoverVerification.rental_id == UUID(rental_id)
        )
    )
    assert hv_row is not None

    # Test expired handover code (5-min expiry).
    hv_row.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()
    exp_res = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": "000000",
            "rental_pass_token": pass_token,
        },
    )
    assert exp_res.status_code == 400
    assert exp_res.json()["code"] == "HANDOVER_CODE_EXPIRED"

    # Regenerate fresh code after expiry -> verify attempt limit (max_attempts=5).
    gen_res2 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert gen_res2.status_code == 200
    hv_row2 = db_session.scalar(
        select(HandoverVerification)
        .where(
            HandoverVerification.rental_id == UUID(rental_id),
            HandoverVerification.status == HandoverVerificationStatus.PENDING.value,
        )
        .order_by(HandoverVerification.created_at.desc())
    )
    assert hv_row2 is not None
    hv_row2.attempt_count = 4
    db_session.commit()
    locked_res = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": "000000",
            "rental_pass_token": pass_token,
        },
    )
    assert locked_res.status_code == 429
    assert locked_res.json()["code"] == "HANDOVER_ATTEMPTS_EXCEEDED"

    # Generate fresh code -> verify succeeds -> reuse prevention!
    gen_res3 = client.post(
        "/api/v1/handovers/generate",
        headers={"Authorization": f"Bearer {renter_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "rental_pass_token": pass_token,
        },
    )
    assert gen_res3.status_code == 200
    code3 = gen_res3.json()["handover_code"]
    ok3 = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": code3,
            "rental_pass_token": pass_token,
        },
    )
    assert ok3.status_code == 200

    reuse_res = client.post(
        "/api/v1/handovers/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "rental_id": rental_id,
            "handover_type": HandoverType.SELF_PICKUP.value,
            "handover_code": code3,
            "rental_pass_token": pass_token,
        },
    )
    assert reuse_res.status_code == 409

    # Test pass expiry rejection.
    rp = db_session.scalar(
        select(RentalPass).where(RentalPass.rental_id == UUID(rental_id))
    )
    assert rp is not None
    rp.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()
    expired_pass = client.post(
        f"/api/v1/rentals/{rental_id}/pass/verify",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"rental_pass_token": pass_token},
    )
    assert expired_pass.status_code == 401
    assert expired_pass.json()["code"] == "PASS_EXPIRED"
