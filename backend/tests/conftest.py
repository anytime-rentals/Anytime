import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.database import get_db
from app.main import create_app
from app.services.redis_service import reset_rate_limits


@pytest.fixture(autouse=True)
def _reset_rate_limit_state() -> Generator[None, None, None]:
    """Ensure rate-limit buckets do not bleed across isolated tests."""
    include_redis = os.getenv("RUN_POSTGRES_TESTS") == "1"
    reset_rate_limits(
        include_redis=include_redis,
        settings=get_settings() if include_redis else None,
    )
    yield
    reset_rate_limits(
        include_redis=include_redis,
        settings=get_settings() if include_redis else None,
    )


@pytest.fixture
def test_db_path(tmp_path: Path) -> Path:
    """Return path to an isolated SQLite database file for the test."""
    return tmp_path / "anytime_test.db"


@pytest.fixture
def test_settings(test_db_path: Path) -> Settings:
    """Provide test Settings wired to the isolated SQLite database."""
    return Settings(
        app_env="test",
        database_url=f"sqlite:///{test_db_path}",
        redis_url="",
        jwt_secret_key="test-secret-key-for-anytime-m1-suite-123456",
    )


@pytest.fixture
def migrated_session_factory(
    test_db_path: Path,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[sessionmaker[Session], None, None]:
    """Run real Alembic migrations on an isolated DB and yield a sessionmaker."""
    monkeypatch.setenv("DATABASE_URL", test_settings.database_url)
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    try:
        yield TestingSessionLocal
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def db_session(
    migrated_session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Provide a direct SQLAlchemy session for test setup and assertions."""
    session = migrated_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the migrated test database."""
    app = create_app(test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        session = migrated_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client
