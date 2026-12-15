"""Add private item pickup address and delivery live GPS tracking columns.

Revision ID: 20261215_0008
Revises: 20261215_0007
Create Date: 2026-12-15 22:30:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0008"
down_revision: str | Sequence[str] | None = "20261215_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "items",
        sa.Column("pickup_address", sa.String(length=500), nullable=True),
    )

    op.add_column(
        "delivery_jobs",
        sa.Column("origin_latitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("origin_longitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("destination_latitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("destination_longitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("last_partner_latitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("last_partner_longitude", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("last_location_accuracy_meters", sa.Float(), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("last_location_recorded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("last_location_received_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column(
            "tracking_active",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "delivery_jobs",
        sa.Column("tracking_stopped_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Backfill existing PICKUP/RETURN jobs cleanly from linked rental/item coordinates.
    op.execute(
        """
        UPDATE delivery_jobs AS dj
        SET origin_latitude = CASE
                WHEN dj.leg_type = 'PICKUP' THEN it.latitude
                ELSE r.delivery_latitude
            END,
            origin_longitude = CASE
                WHEN dj.leg_type = 'PICKUP' THEN it.longitude
                ELSE r.delivery_longitude
            END,
            destination_latitude = CASE
                WHEN dj.leg_type = 'PICKUP' THEN r.delivery_latitude
                ELSE it.latitude
            END,
            destination_longitude = CASE
                WHEN dj.leg_type = 'PICKUP' THEN r.delivery_longitude
                ELSE it.longitude
            END
        FROM rentals AS r
        JOIN items AS it ON it.id = r.item_id
        WHERE dj.rental_id = r.id
          AND dj.origin_latitude IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("delivery_jobs", "tracking_stopped_at")
    op.drop_column("delivery_jobs", "tracking_active")
    op.drop_column("delivery_jobs", "last_location_received_at")
    op.drop_column("delivery_jobs", "last_location_recorded_at")
    op.drop_column("delivery_jobs", "last_location_accuracy_meters")
    op.drop_column("delivery_jobs", "last_partner_longitude")
    op.drop_column("delivery_jobs", "last_partner_latitude")
    op.drop_column("delivery_jobs", "destination_longitude")
    op.drop_column("delivery_jobs", "destination_latitude")
    op.drop_column("delivery_jobs", "origin_longitude")
    op.drop_column("delivery_jobs", "origin_latitude")
    op.drop_column("items", "pickup_address")
