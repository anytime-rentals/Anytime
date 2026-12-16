from collections.abc import Generator
from typing import Literal

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return lazily initialized SQLAlchemy engine with bounded pooling."""
    global _engine
    if _engine is None:
        settings = get_settings()
        is_sqlite = settings.database_url.startswith("sqlite")
        engine_kwargs: dict[str, object] = {
            "pool_pre_ping": True,
            "future": True,
        }
        if not is_sqlite:
            engine_kwargs.update(
                {
                    "pool_size": settings.db_pool_size,
                    "max_overflow": settings.db_max_overflow,
                    "pool_timeout": settings.db_pool_timeout_seconds,
                    "pool_recycle": settings.db_pool_recycle_seconds,
                }
            )
        _engine = create_engine(settings.database_url, **engine_kwargs)
    return _engine


def reset_engine() -> None:
    """Reset cached engine & session factory (safe for tests with custom DB URLs)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_pool_metrics() -> dict[str, int | str]:
    """Inspect current SQLAlchemy pool telemetry without exposing DSN credentials."""
    if _engine is None:
        return {"status": "uninitialized", "size": 0, "checked_out": 0, "overflow": 0}
    pool = _engine.pool
    return {
        "status": "active",
        "size": int(getattr(pool, "size", lambda: 0)()),
        "checked_out": int(getattr(pool, "checkedout", lambda: 0)()),
        "overflow": int(getattr(pool, "overflow", lambda: 0)()),
    }


def get_session_factory() -> sessionmaker[Session]:
    """Return lazily initialized SQLAlchemy session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database_health() -> Literal["connected", "unavailable"]:
    """Execute a lightweight connectivity check against the configured database."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return "connected"
    except SQLAlchemyError:
        return "unavailable"
