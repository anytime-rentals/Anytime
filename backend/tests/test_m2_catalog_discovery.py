from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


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


def _sample_item_payload(
    *,
    title: str = "Sony A7 IV Camera Kit",
    category: str = "Cameras",
    daily_rate_paise: int = 120000,
    city: str = "Bengaluru",
    latitude: float = 12.9716,
    longitude: float = 77.5946,
    allows_delivery_pickup: bool = True,
    allows_delivery_return: bool = False,
) -> dict:
    return {
        "title": title,
        "description": "Full-frame mirrorless rental kit with 28-70mm lens and batteries.",
        "category": category,
        "condition_summary": "Mint condition, sensor cleaned recently",
        "daily_rate_paise": daily_rate_paise,
        "weekly_rate_paise": daily_rate_paise * 6,
        "security_deposit_paise": 500000,
        "latitude": latitude,
        "longitude": longitude,
        "city": city,
        "neighborhood": "Indiranagar",
        "allows_self_pickup": True,
        "allows_delivery_pickup": allows_delivery_pickup,
        "allows_self_return": True,
        "allows_delivery_return": allows_delivery_return,
        "media": [
            {
                "media_url": "https://cdn.example.com/items/sony-a7iv.jpg",
                "media_type": "IMAGE",
                "sort_order": 0,
            }
        ],
    }


def test_create_update_item_and_enforce_self_fulfillment_invariants(
    client: TestClient,
) -> None:
    owner = _register_user(client, "owner1@example.com", "Owner One")
    owner_token = owner["tokens"]["access_token"]

    # Attempting to disable self-pickup is rejected at validation level.
    bad_payload = _sample_item_payload()
    bad_payload["allows_self_pickup"] = False
    bad_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json=bad_payload,
    )
    assert bad_res.status_code == 422

    # Valid rental-only item creation.
    create_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json=_sample_item_payload(),
    )
    assert create_res.status_code == 201
    item = create_res.json()
    item_id = item["id"]
    assert item["allows_self_pickup"] is True
    assert item["allows_self_return"] is True
    assert item["allows_delivery_pickup"] is True
    assert item["allows_delivery_return"] is False
    assert len(item["media"]) == 1

    # Another user cannot modify this owner's listing.
    other = _register_user(client, "other@example.com", "Other User")
    other_token = other["tokens"]["access_token"]
    forbidden_patch = client.patch(
        f"/api/v1/items/{item_id}",
        headers={"Authorization": f"Bearer {other_token}"},
        json={"daily_rate_paise": 99900},
    )
    assert forbidden_patch.status_code == 403

    # Owner updates rate and toggles delivery return independently.
    patch_res = client.patch(
        f"/api/v1/items/{item_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"daily_rate_paise": 110000, "allows_delivery_return": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["daily_rate_paise"] == 110000
    assert patch_res.json()["allows_delivery_return"] is True
    assert patch_res.json()["allows_self_return"] is True


def test_owner_membership_listing_limit_enforced_from_db(client: TestClient) -> None:
    owner = _register_user(client, "limit@example.com", "Limit Owner")
    token = owner["tokens"]["access_token"]

    # OWNER_FREE plan permits 3 active listings.
    for idx in range(3):
        res = client.post(
            "/api/v1/items",
            headers={"Authorization": f"Bearer {token}"},
            json=_sample_item_payload(title=f"Rental Tool #{idx + 1}"),
        )
        assert res.status_code == 201

    fourth = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_item_payload(title="Fourth Tool Blocked"),
    )
    assert fourth.status_code == 403
    assert fourth.json()["code"] == "LISTING_LIMIT_REACHED"

    # Upgrading to OWNER_PLUS (limit 15) unlocks creating the 4th listing.
    plans = client.get("/api/v1/memberships/plans?role_scope=OWNER").json()
    plus_plan = next(p for p in plans if p["code"] == "OWNER_PLUS")
    sub = client.post(
        "/api/v1/memberships/subscribe",
        headers={"Authorization": f"Bearer {token}"},
        json={"plan_id": plus_plan["id"]},
    )
    assert sub.status_code == 200

    fourth_after_upgrade = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_item_payload(title="Fourth Tool Allowed"),
    )
    assert fourth_after_upgrade.status_code == 201


def test_nearby_geo_discovery_and_availability_filtering(client: TestClient) -> None:
    owner = _register_user(client, "geo@example.com", "Geo Owner")
    token = owner["tokens"]["access_token"]

    # Item 1: Bengaluru central (~0 km from 12.9716, 77.5946)
    res1 = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_item_payload(
            title="Bosch Rotary Hammer",
            category="Tools",
            daily_rate_paise=45000,
            city="Bengaluru",
            latitude=12.9716,
            longitude=77.5946,
        ),
    )
    assert res1.status_code == 201
    item1_id = res1.json()["id"]

    # Item 2: ~8 km away in Bengaluru
    res2 = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_item_payload(
            title="Camping Tent 4P",
            category="Outdoors",
            daily_rate_paise=60000,
            city="Bengaluru",
            latitude=13.0358,
            longitude=77.5970,
        ),
    )
    assert res2.status_code == 201

    # Item 3: Mumbai (~845 km away)
    res3 = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {token}"},
        json=_sample_item_payload(
            title="DJI Gimbal",
            category="Cameras",
            daily_rate_paise=80000,
            city="Mumbai",
            latitude=19.0760,
            longitude=72.8777,
        ),
    )
    assert res3.status_code == 201

    # Nearby search within 15 km returns 2 Bengaluru items sorted by distance.
    nearby = client.get(
        "/api/v1/items",
        params={"lat": 12.9716, "lng": 77.5946, "radius_km": 15},
    )
    assert nearby.status_code == 200
    data = nearby.json()
    assert data["total"] == 2
    assert data["items"][0]["title"] == "Bosch Rotary Hammer"
    assert data["items"][0]["distance_km"] == 0.0
    assert data["items"][1]["title"] == "Camping Tent 4P"
    assert data["items"][1]["distance_km"] > 5.0

    # Block Item 1 for tomorrow..day+3 and verify date-window filter excludes it.
    start = datetime.now(UTC) + timedelta(days=1)
    end = start + timedelta(days=2)
    block_res = client.post(
        f"/api/v1/items/{item1_id}/availability-blocks",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "starts_at": start.isoformat(),
            "ends_at": end.isoformat(),
            "notes": "Owner personal use",
        },
    )
    assert block_res.status_code == 201
    block_id = block_res.json()["id"]

    # Overlapping block rejected with 409.
    conflict = client.post(
        f"/api/v1/items/{item1_id}/availability-blocks",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "starts_at": (start + timedelta(hours=2)).isoformat(),
            "ends_at": (end + timedelta(hours=2)).isoformat(),
        },
    )
    assert conflict.status_code == 409

    available_only = client.get(
        "/api/v1/items",
        params={
            "lat": 12.9716,
            "lng": 77.5946,
            "radius_km": 15,
            "start_at": (start + timedelta(hours=1)).isoformat(),
            "end_at": (end - timedelta(hours=1)).isoformat(),
        },
    )
    assert available_only.status_code == 200
    assert available_only.json()["total"] == 1
    assert available_only.json()["items"][0]["title"] == "Camping Tent 4P"

    # Removing the block restores availability.
    del_block = client.delete(
        f"/api/v1/items/{item1_id}/availability-blocks/{block_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_block.status_code == 204
    restored = client.get(
        "/api/v1/items",
        params={
            "lat": 12.9716,
            "lng": 77.5946,
            "radius_km": 15,
            "start_at": (start + timedelta(hours=1)).isoformat(),
            "end_at": (end - timedelta(hours=1)).isoformat(),
        },
    )
    assert restored.json()["total"] == 2
