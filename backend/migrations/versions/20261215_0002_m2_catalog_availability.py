"""M2 rental-only catalog, media, and availability blocks.

Revision ID: 20261215_0002
Revises: 20261215_0001
Create Date: 2026-12-15 17:19:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0002"
down_revision: str | Sequence[str] | None = "20261215_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "items",
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("condition_summary", sa.String(length=255), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("hourly_rate_paise", sa.Integer(), nullable=True),
        sa.Column("daily_rate_paise", sa.Integer(), nullable=False),
        sa.Column("weekly_rate_paise", sa.Integer(), nullable=True),
        sa.Column("security_deposit_paise", sa.Integer(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("neighborhood", sa.String(length=100), nullable=True),
        sa.Column("allows_self_pickup", sa.Boolean(), nullable=False),
        sa.Column("allows_delivery_pickup", sa.Boolean(), nullable=False),
        sa.Column("allows_self_return", sa.Boolean(), nullable=False),
        sa.Column("allows_delivery_return", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("daily_rate_paise > 0", name="ck_items_daily_rate_positive"),
        sa.CheckConstraint(
            "security_deposit_paise >= 0",
            name="ck_items_deposit_non_negative",
        ),
        sa.CheckConstraint(
            "allows_self_pickup IS TRUE",
            name="ck_items_self_pickup_always_true",
        ),
        sa.CheckConstraint(
            "allows_self_return IS TRUE",
            name="ck_items_self_return_always_true",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_items_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_items"),
    )
    op.create_index("ix_items_owner_id", "items", ["owner_id"], unique=False)
    op.create_index("ix_items_category", "items", ["category"], unique=False)
    op.create_index("ix_items_city", "items", ["city"], unique=False)
    op.create_index("ix_items_is_active", "items", ["is_active"], unique=False)

    op.create_table(
        "item_media",
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("media_url", sa.String(length=500), nullable=False),
        sa.Column("object_key", sa.String(length=255), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_item_media_item_id_items",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_item_media"),
    )
    op.create_index("ix_item_media_item_id", "item_media", ["item_id"], unique=False)

    op.create_table(
        "item_availability_blocks",
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "ends_at > starts_at",
            name="ck_item_availability_blocks_block_window_valid",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_item_availability_blocks_item_id_items",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_item_availability_blocks"),
    )
    op.create_index(
        "ix_item_availability_blocks_item_id",
        "item_availability_blocks",
        ["item_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_item_availability_blocks_item_id",
        table_name="item_availability_blocks",
    )
    op.drop_table("item_availability_blocks")

    op.drop_index("ix_item_media_item_id", table_name="item_media")
    op.drop_table("item_media")

    op.drop_index("ix_items_is_active", table_name="items")
    op.drop_index("ix_items_city", table_name="items")
    op.drop_index("ix_items_category", table_name="items")
    op.drop_index("ix_items_owner_id", table_name="items")
    op.drop_table("items")
