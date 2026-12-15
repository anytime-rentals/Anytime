from fastapi.testclient import TestClient

from app.core import (
    AccountCapability,
    FulfillmentMode,
    MembershipPlanTier,
    RentalStatus,
)
from app.modules import PLANNED_MODULES


def test_root_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "ANYTIME"
    assert payload["database"] == "not_configured"


def test_api_v1_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "0.1.0"


def test_domain_enums_reflect_product_invariants() -> None:
    assert set(AccountCapability) == {"OWNER", "RENTER"}
    assert set(FulfillmentMode) == {"SELF", "DELIVERY"}
    assert "ACTIVE" in set(RentalStatus)
    assert set(MembershipPlanTier) == {"FREE", "BASIC", "PLUS", "PRO"}
    assert "rentals" in PLANNED_MODULES
