"""Add database-managed hierarchical categories and item attributes.

Revision ID: 20261215_0009
Revises: 20261215_0008
Create Date: 2026-12-15 23:10:00

"""
from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

from app.modules.categories.seed_data import INITIAL_CATEGORY_TREE

# revision identifiers, used by Alembic.
revision: str = "20261215_0009"
down_revision: str | Sequence[str] | None = "20261215_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    categories_table = op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon_name", sa.String(length=64), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("attribute_schema_json", sa.JSON(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name=op.f("fk_categories_parent_id_categories"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
    )
    op.create_index(op.f("ix_categories_slug"), "categories", ["slug"], unique=True)
    op.create_index(
        op.f("ix_categories_parent_id"), "categories", ["parent_id"], unique=False
    )
    op.create_index(
        op.f("ix_categories_is_active"), "categories", ["is_active"], unique=False
    )

    with op.batch_alter_table("items") as batch_op:
        batch_op.add_column(sa.Column("category_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("subcategory_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "attributes_json",
                sa.JSON(),
                server_default=sa.text("'{}'"),
                nullable=False,
            )
        )
        batch_op.create_index(op.f("ix_items_category_id"), ["category_id"], unique=False)
        batch_op.create_index(
            op.f("ix_items_subcategory_id"), ["subcategory_id"], unique=False
        )
        batch_op.create_foreign_key(
            op.f("fk_items_category_id_categories"),
            "categories",
            ["category_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_items_subcategory_id_categories"),
            "categories",
            ["subcategory_id"],
            ["id"],
            ondelete="SET NULL",
        )

    root_rows: list[dict] = []
    sub_rows: list[dict] = []
    root_ids_by_name: dict[str, object] = {}

    for root in INITIAL_CATEGORY_TREE:
        root_id = uuid4()
        root_ids_by_name[root["name"].lower()] = root_id
        root_rows.append(
            {
                "id": root_id,
                "parent_id": None,
                "slug": root["slug"],
                "name": root["name"],
                "description": root.get("description"),
                "icon_name": root.get("icon_name", "package"),
                "image_url": root.get("image_url"),
                "attribute_schema_json": root.get("attribute_schema", []),
                "sort_order": root.get("sort_order", 0),
                "is_active": True,
            }
        )
        for sub_idx, sub in enumerate(root.get("subcategories", []), start=1):
            sub_rows.append(
                {
                    "id": uuid4(),
                    "parent_id": root_id,
                    "slug": sub["slug"],
                    "name": sub["name"],
                    "description": sub.get("description"),
                    "icon_name": sub.get("icon_name", root.get("icon_name", "package")),
                    "image_url": sub.get("image_url"),
                    "attribute_schema_json": sub.get("attribute_schema", []),
                    "sort_order": sub_idx,
                    "is_active": True,
                }
            )

    op.bulk_insert(categories_table, root_rows)
    if sub_rows:
        op.bulk_insert(categories_table, sub_rows)

    # Backfill existing items cleanly onto matching seeded main categories where recognizable.
    conn = op.get_bind()
    legacy_aliases = {
        "camera": "cameras & drones",
        "cameras": "cameras & drones",
        "audio": "audio & video",
        "tools": "tools & diy",
        "camping": "camping & outdoor",
        "sports": "sports & fitness",
        "gaming": "gaming",
        "electronics": "electronics",
        "computers": "computers & accessories",
        "music": "musical instruments",
        "furniture": "furniture",
        "appliances": "home appliances",
    }
    items = conn.execute(sa.text("SELECT id, category FROM items")).fetchall()
    for row in items:
        cat_raw = (row[1] or "").strip().lower()
        target_id = root_ids_by_name.get(cat_raw)
        if target_id is None:
            for alias, canonical_name in legacy_aliases.items():
                if alias in cat_raw:
                    target_id = root_ids_by_name.get(canonical_name)
                    break
        if target_id is None:
            target_id = root_ids_by_name.get("other items")
        if target_id is not None:
            conn.execute(
                sa.text("UPDATE items SET category_id = :cat_id WHERE id = :item_id"),
                {"cat_id": target_id, "item_id": row[0]},
            )


def downgrade() -> None:
    with op.batch_alter_table("items") as batch_op:
        batch_op.drop_constraint(
            op.f("fk_items_subcategory_id_categories"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            op.f("fk_items_category_id_categories"), type_="foreignkey"
        )
        batch_op.drop_index(op.f("ix_items_subcategory_id"))
        batch_op.drop_index(op.f("ix_items_category_id"))
        batch_op.drop_column("attributes_json")
        batch_op.drop_column("subcategory_id")
        batch_op.drop_column("category_id")

    op.drop_index(op.f("ix_categories_is_active"), table_name="categories")
    op.drop_index(op.f("ix_categories_parent_id"), table_name="categories")
    op.drop_index(op.f("ix_categories_slug"), table_name="categories")
    op.drop_table("categories")
