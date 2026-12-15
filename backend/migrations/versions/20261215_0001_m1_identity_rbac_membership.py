"""M1 identity, RBAC, session, and membership schema.

Revision ID: 20261215_0001
Revises:
Create Date: 2026-12-15 17:06:00

"""
from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("active_role", sa.String(length=32), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("phone", name="uq_users_phone"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("neighborhood", sa.String(length=100), nullable=True),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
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
            ["user_id"],
            ["users.id"],
            name="fk_user_profiles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_profiles"),
        sa.UniqueConstraint("user_id", name="uq_user_profiles_user_id"),
    )

    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=True),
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
            ["granted_by_user_id"],
            ["users.id"],
            name="fk_user_roles_granted_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_roles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_roles"),
        sa.UniqueConstraint("user_id", "role", name="uq_user_roles_user_id_role"),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"], unique=False)

    op.create_table(
        "delivery_partner_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_type", sa.String(length=50), nullable=False),
        sa.Column("service_area", sa.String(length=150), nullable=False),
        sa.Column("license_number", sa.String(length=100), nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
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
            ["user_id"],
            ["users.id"],
            name="fk_delivery_partner_profiles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_partner_profiles"),
        sa.UniqueConstraint("user_id", name="uq_delivery_partner_profiles_user_id"),
    )

    op.create_table(
        "auth_sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
        sa.Column("active_role", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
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
            ["user_id"],
            ["users.id"],
            name="fk_auth_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_auth_sessions"),
    )
    op.create_index(
        "ix_auth_sessions_refresh_token_hash",
        "auth_sessions",
        ["refresh_token_hash"],
        unique=True,
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"], unique=False)

    op.create_table(
        "password_reset_tokens",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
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
            ["user_id"],
            ["users.id"],
            name="fk_password_reset_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_password_reset_tokens"),
    )
    op.create_index(
        "ix_password_reset_tokens_token_hash",
        "password_reset_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
        unique=False,
    )

    membership_plans_table = op.create_table(
        "membership_plans",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("role_scope", sa.String(length=32), nullable=False),
        sa.Column("tier", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("monthly_price_paise", sa.Integer(), nullable=False),
        sa.Column("billing_interval_days", sa.Integer(), nullable=False),
        sa.Column("entitlements_json", sa.JSON(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_membership_plans"),
    )
    op.create_index("ix_membership_plans_code", "membership_plans", ["code"], unique=True)
    op.create_index(
        "ix_membership_plans_role_scope",
        "membership_plans",
        ["role_scope"],
        unique=False,
    )

    op.create_table(
        "user_memberships",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("role_scope", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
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
            ["plan_id"],
            ["membership_plans.id"],
            name="fk_user_memberships_plan_id_membership_plans",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_memberships_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_memberships"),
    )
    op.create_index(
        "ix_user_memberships_role_scope",
        "user_memberships",
        ["role_scope"],
        unique=False,
    )
    op.create_index("ix_user_memberships_status", "user_memberships", ["status"], unique=False)
    op.create_index(
        "ix_user_memberships_user_id",
        "user_memberships",
        ["user_id"],
        unique=False,
    )

    # Seed initial configurable Owner and Renter plans (prices editable via admin/DB)
    op.bulk_insert(
        membership_plans_table,
        [
            {
                "id": uuid4(),
                "code": "OWNER_FREE",
                "role_scope": "OWNER",
                "tier": "FREE",
                "name": "Owner Free",
                "description": "Default owner tier for listing items with self-handover.",
                "currency": "INR",
                "monthly_price_paise": 0,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_active_listings": 3,
                    "platform_fee_bps": 1000,
                    "priority_listing_boost": False,
                },
                "is_default": True,
                "is_active": True,
            },
            {
                "id": uuid4(),
                "code": "OWNER_PLUS",
                "role_scope": "OWNER",
                "tier": "PLUS",
                "name": "Owner Plus",
                "description": "Expanded owner listing capacity and reduced platform fee.",
                "currency": "INR",
                "monthly_price_paise": 9900,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_active_listings": 15,
                    "platform_fee_bps": 700,
                    "priority_listing_boost": True,
                },
                "is_default": False,
                "is_active": True,
            },
            {
                "id": uuid4(),
                "code": "OWNER_PRO",
                "role_scope": "OWNER",
                "tier": "PRO",
                "name": "Owner Pro",
                "description": "High-volume owner tier with lowest platform fee.",
                "currency": "INR",
                "monthly_price_paise": 24900,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_active_listings": 100,
                    "platform_fee_bps": 400,
                    "priority_listing_boost": True,
                },
                "is_default": False,
                "is_active": True,
            },
            {
                "id": uuid4(),
                "code": "RENTER_BASIC",
                "role_scope": "RENTER",
                "tier": "BASIC",
                "name": "Renter Basic",
                "description": "Default renter tier with full access to self-pickup and self-return.",
                "currency": "INR",
                "monthly_price_paise": 0,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_concurrent_rentals": 2,
                    "delivery_discount_bps": 0,
                    "priority_support": False,
                },
                "is_default": True,
                "is_active": True,
            },
            {
                "id": uuid4(),
                "code": "RENTER_PLUS",
                "role_scope": "RENTER",
                "tier": "PLUS",
                "name": "Renter Plus",
                "description": "Higher active rental cap and optional delivery fee discount.",
                "currency": "INR",
                "monthly_price_paise": 4900,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_concurrent_rentals": 5,
                    "delivery_discount_bps": 1000,
                    "priority_support": False,
                },
                "is_default": False,
                "is_active": True,
            },
            {
                "id": uuid4(),
                "code": "RENTER_PRO",
                "role_scope": "RENTER",
                "tier": "PRO",
                "name": "Renter Pro",
                "description": "Maximum concurrent rentals, deeper delivery discount, priority support.",
                "currency": "INR",
                "monthly_price_paise": 9900,
                "billing_interval_days": 30,
                "entitlements_json": {
                    "max_concurrent_rentals": 15,
                    "delivery_discount_bps": 2500,
                    "priority_support": True,
                },
                "is_default": False,
                "is_active": True,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_user_memberships_user_id", table_name="user_memberships")
    op.drop_index("ix_user_memberships_status", table_name="user_memberships")
    op.drop_index("ix_user_memberships_role_scope", table_name="user_memberships")
    op.drop_table("user_memberships")

    op.drop_index("ix_membership_plans_role_scope", table_name="membership_plans")
    op.drop_index("ix_membership_plans_code", table_name="membership_plans")
    op.drop_table("membership_plans")

    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_refresh_token_hash", table_name="auth_sessions")
    op.drop_table("auth_sessions")

    op.drop_table("delivery_partner_profiles")

    op.drop_index("ix_user_roles_user_id", table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_table("user_profiles")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
