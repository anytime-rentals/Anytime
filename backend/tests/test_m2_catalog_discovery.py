from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.enums import UserRole
from app.core.security import hash_password
from app.models import User, UserProfile, UserRoleAssignment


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


def _create_admin_token(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="cat.admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        active_role=UserRole.ADMIN.value,
        is_verified=True,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    db_session.add(UserProfile(user_id=admin.id, full_name="Catalog Admin"))
    db_session.add(
        UserRoleAssignment(
            user_id=admin.id,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
    )
    db_session.commit()
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "cat.admin@example.com", "password": "AdminPass123!"},
    )
    assert login_res.status_code == 200
    return login_res.json()["tokens"]["access_token"]


def test_hierarchical_categories_attributes_photo_upload_and_admin_ops(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    test_settings.storage_backend_mode = "memory"
    cats_res = client.get("/api/v1/categories")
    assert cats_res.status_code == 200
    categories = cats_res.json()
    assert len(categories) == 19
    cam_cat = next(c for c in categories if c["slug"] == "cameras-drones")
    sub_mirrorless = next(
        s for s in cam_cat["subcategories"] if s["slug"] == "mirrorless-cameras"
    )
    assert len(cam_cat["attribute_schema"]) >= 2

    owner = _register_user(client, "cat.owner@example.com", "Category Owner")
    owner_token = owner["tokens"]["access_token"]

    # Non-admin cannot create or modify categories.
    forbidden = client.post(
        "/api/v1/admin/categories",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"slug": "hacked", "name": "Hacked"},
    )
    assert forbidden.status_code == 403

    # Upload real PNG listing photo via MinIO/storage service and serve it back.
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    upload_res = client.post(
        "/api/v1/items/media/upload",
        headers={
            "Authorization": f"Bearer {owner_token}",
            "Content-Type": "image/png",
        },
        content=png_bytes,
    )
    assert upload_res.status_code == 201
    uploaded = upload_res.json()
    assert uploaded["object_key"].startswith("items/catalog/")

    served = client.get(uploaded["media_url"])
    assert served.status_code == 200
    assert served.content == png_bytes

    # Guard prevents reading private rental evidence keys via catalog endpoint.
    blocked_evidence = client.get(
        "/api/v1/items/media-content/rentals/secret-rental/evidence.jpg"
    )
    assert blocked_evidence.status_code == 403

    # Owner publishes item linked to hierarchical category + subcategory + attributes.
    create_payload = _sample_item_payload(title="Fujifilm X-T5 Mirrorless Body")
    create_payload["category_id"] = cam_cat["id"]
    create_payload["subcategory_id"] = sub_mirrorless["id"]
    create_payload["attributes"] = {"brand": "Fujifilm", "mount": "X-Mount"}
    create_payload["media"] = [
        {
            "media_url": uploaded["media_url"],
            "object_key": uploaded["object_key"],
            "media_type": "IMAGE",
            "sort_order": 0,
        }
    ]
    item_res = client.post(
        "/api/v1/items",
        headers={"Authorization": f"Bearer {owner_token}"},
        json=create_payload,
    )
    assert item_res.status_code == 201
    created = item_res.json()
    assert created["category"] == "Cameras & Drones"
    assert created["subcategory_id"] == sub_mirrorless["id"]
    assert created["subcategory_name"] == "Mirrorless Cameras"
    assert created["attributes"]["brand"] == "Fujifilm"

    # Filtering by subcategory_id returns the matching item cleanly.
    filtered = client.get(
        "/api/v1/items",
        params={"category_id": cam_cat["id"], "subcategory_id": sub_mirrorless["id"]},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Admin can manage categories, moderate listings, and inspect rentals.
    admin_token = _create_admin_token(client, db_session)
    new_cat_res = client.post(
        "/api/v1/admin/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "parent_id": cam_cat["id"],
            "slug": "cinema-lenses",
            "name": "Cinema Lenses",
            "icon_name": "aperture",
        },
    )
    assert new_cat_res.status_code == 201

    admin_items = client.get(
        "/api/v1/admin/items",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_items.status_code == 200
    assert any(i["id"] == created["id"] for i in admin_items.json())

    pause_res = client.patch(
        f"/api/v1/admin/items/{created['id']}/moderation",
        headers={"Authorization": f"Bearer {admin_token}"},
        params={"is_active": False},
    )
    assert pause_res.status_code == 200
    assert pause_res.json()["is_active"] is False

    admin_rentals = client.get(
        "/api/v1/admin/rentals",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_rentals.status_code == 200
