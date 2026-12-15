"""Add stage-aware per-party lock timestamps on evidence checkpoints.

Revision ID: 20261215_0007
Revises: 20261215_0006
Create Date: 2026-12-15 21:20:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0007"
down_revision: str | Sequence[str] | None = "20261215_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rental_evidence_checkpoints",
        sa.Column("owner_locked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "rental_evidence_checkpoints",
        sa.Column("renter_locked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        """
        UPDATE rental_evidence_checkpoints
        SET owner_locked_at = locked_at,
            renter_locked_at = locked_at
        WHERE locked_at IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_column("rental_evidence_checkpoints", "renter_locked_at")
    op.drop_column("rental_evidence_checkpoints", "owner_locked_at")
