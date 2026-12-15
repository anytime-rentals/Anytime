"""Central ORM model registry imported by Alembic migrations."""

from app.database.base import Base

# Domain models will be registered here starting in M1 (users, listings, rentals, etc.).
__all__ = ["Base"]
