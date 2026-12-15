import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """Provide a FastAPI TestClient for M0 endpoint tests."""
    return TestClient(create_app())
