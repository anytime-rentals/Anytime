"""M4 optional delivery partner operations, pricing, jobs, OTPs, complaints, and admin audit.

Revision ID: 20261215_0004
Revises: 20261215_0003
Create Date: 2026-12-15 17:37:00

"""
from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0004"
down_revision: str | Sequence[str] | None = "20261215_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("delivery_partner_profiles") as batch_op:
        batch_op.add_column(sa.Column("vehicle_details", sa.String(length=255), nullable=True))
        batch_op.add_column(
            sa.Column("verification_doc_ref", sa.String(length=255), nullable=True)
        )
        batch_op.add_column(sa.Column("contact_phone", sa.String(length=32), nullable=True))
        batch_op.add_column(
            sa.Column("is_available", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
        batch_op.add_column(sa.Column("rejection_reason", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("approved_by_admin_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_delivery_partner_profiles_approved_by_admin_id_users",
            "users",
            ["approved_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("negotiation_offers") as batch_op:
        batch_op.add_column(
            sa.Column(
                "pickup_delivery_fee_paise",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "return_delivery_fee_paise",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("delivery_address", sa.String(length=500), nullable=True))
        batch_op.add_column(sa.Column("delivery_latitude", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("delivery_longitude", sa.Float(), nullable=True))

    with op.batch_alter_table("rentals") as batch_op:
        batch_op.add_column(
            sa.Column(
                "agreed_pickup_delivery_fee_paise",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "agreed_return_delivery_fee_paise",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("delivery_address_snapshot", sa.String(length=500), nullable=True)
        )
        batch_op.add_column(sa.Column("delivery_latitude", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("delivery_longitude", sa.Float(), nullable=True))

    pricing_table = op.create_table(
        "delivery_pricing_configs",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("pricing_mode", sa.String(length=16), nullable=False),
        sa.Column("base_pickup_fee_paise", sa.Integer(), nullable=False),
        sa.Column("base_return_fee_paise", sa.Integer(), nullable=False),
        sa.Column("per_km_rate_paise", sa.Integer(), nullable=False),
        sa.Column("min_fee_paise", sa.Integer(), nullable=False),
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
        sa.CheckConstraint(
            "base_pickup_fee_paise >= 0",
            name="ck_delivery_pricing_configs_pickup_fee_non_negative",
        ),
        sa.CheckConstraint(
            "base_return_fee_paise >= 0",
            name="ck_delivery_pricing_configs_return_fee_non_negative",
        ),
        sa.CheckConstraint(
            "per_km_rate_paise >= 0",
            name="ck_delivery_pricing_configs_per_km_non_negative",
        ),
        sa.CheckConstraint(
            "min_fee_paise >= 0",
            name="ck_delivery_pricing_configs_min_fee_non_negative",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_pricing_configs"),
    )
    op.create_index(
        "ix_delivery_pricing_configs_city",
        "delivery_pricing_configs",
        ["city"],
        unique=False,
    )
    op.create_index(
        "ix_delivery_pricing_configs_code",
        "delivery_pricing_configs",
        ["code"],
        unique=True,
    )

    op.bulk_insert(
        pricing_table,
        [
            {
                "id": uuid4(),
                "code": "DEFAULT_INR",
                "name": "Standard City Delivery Pricing",
                "city": None,
                "currency": "INR",
                "pricing_mode": "DISTANCE",
                "base_pickup_fee_paise": 4900,
                "base_return_fee_paise": 4900,
                "per_km_rate_paise": 1000,
                "min_fee_paise": 4900,
                "is_default": True,
                "is_active": True,
            }
        ],
    )

    op.create_table(
        "delivery_jobs",
        sa.Column("job_code", sa.String(length=32), nullable=False),
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("rental_code", sa.String(length=32), nullable=False),
        sa.Column("leg_type", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("assigned_partner_id", sa.Uuid(), nullable=True),
        sa.Column("offered_to_partner_id", sa.Uuid(), nullable=True),
        sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("service_area", sa.String(length=150), nullable=False),
        sa.Column("origin_neighborhood", sa.String(length=100), nullable=True),
        sa.Column("destination_neighborhood", sa.String(length=100), nullable=True),
        sa.Column("origin_address", sa.String(length=500), nullable=False),
        sa.Column("destination_address", sa.String(length=500), nullable=False),
        sa.Column("estimated_distance_km", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("delivery_fee_paise", sa.Integer(), nullable=False),
        sa.Column("pricing_rule_code", sa.String(length=64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("in_transit_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.String(length=255), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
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
            "delivery_fee_paise >= 0",
            name="ck_delivery_jobs_job_fee_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_partner_id"],
            ["users.id"],
            name="fk_delivery_jobs_assigned_partner_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["offered_to_partner_id"],
            ["users.id"],
            name="fk_delivery_jobs_offered_to_partner_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["rental_id"],
            ["rentals.id"],
            name="fk_delivery_jobs_rental_id_rentals",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_jobs"),
        sa.UniqueConstraint("rental_id", "leg_type", name="uq_delivery_jobs_rental_leg"),
    )
    op.create_index(
        "ix_delivery_jobs_assigned_partner_id",
        "delivery_jobs",
        ["assigned_partner_id"],
        unique=False,
    )
    op.create_index("ix_delivery_jobs_city", "delivery_jobs", ["city"], unique=False)
    op.create_index("ix_delivery_jobs_job_code", "delivery_jobs", ["job_code"], unique=True)
    op.create_index("ix_delivery_jobs_leg_type", "delivery_jobs", ["leg_type"], unique=False)
    op.create_index(
        "ix_delivery_jobs_offered_to_partner_id",
        "delivery_jobs",
        ["offered_to_partner_id"],
        unique=False,
    )
    op.create_index(
        "ix_delivery_jobs_rental_code", "delivery_jobs", ["rental_code"], unique=False
    )
    op.create_index(
        "ix_delivery_jobs_rental_id", "delivery_jobs", ["rental_id"], unique=False
    )
    op.create_index("ix_delivery_jobs_status", "delivery_jobs", ["status"], unique=False)

    op.create_table(
        "delivery_job_otps",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=16), nullable=False),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("otp_salt", sa.String(length=64), nullable=False),
        sa.Column("issued_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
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
            ["issued_by_user_id"],
            ["users.id"],
            name="fk_delivery_job_otps_issued_by_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["delivery_jobs.id"],
            name="fk_delivery_job_otps_job_id_delivery_jobs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_delivery_job_otps_verified_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_job_otps"),
    )
    op.create_index("ix_delivery_job_otps_job_id", "delivery_job_otps", ["job_id"], unique=False)
    op.create_index("ix_delivery_job_otps_purpose", "delivery_job_otps", ["purpose"], unique=False)

    op.create_table(
        "delivery_job_events",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
            ["actor_id"],
            ["users.id"],
            name="fk_delivery_job_events_actor_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["delivery_jobs.id"],
            name="fk_delivery_job_events_job_id_delivery_jobs",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_job_events"),
    )
    op.create_index(
        "ix_delivery_job_events_job_id", "delivery_job_events", ["job_id"], unique=False
    )

    op.create_table(
        "delivery_complaints",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("reported_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_by_admin_id", sa.Uuid(), nullable=True),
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
            ["job_id"],
            ["delivery_jobs.id"],
            name="fk_delivery_complaints_job_id_delivery_jobs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rental_id"],
            ["rentals.id"],
            name="fk_delivery_complaints_rental_id_rentals",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reported_by_user_id"],
            ["users.id"],
            name="fk_delivery_complaints_reported_by_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_admin_id"],
            ["users.id"],
            name="fk_delivery_complaints_resolved_by_admin_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_complaints"),
    )
    op.create_index(
        "ix_delivery_complaints_job_id", "delivery_complaints", ["job_id"], unique=False
    )
    op.create_index(
        "ix_delivery_complaints_rental_id", "delivery_complaints", ["rental_id"], unique=False
    )
    op.create_index(
        "ix_delivery_complaints_status", "delivery_complaints", ["status"], unique=False
    )

    op.create_table(
        "admin_audit_logs",
        sa.Column("actor_admin_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
            ["actor_admin_id"],
            ["users.id"],
            name="fk_admin_audit_logs_actor_admin_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_admin_audit_logs"),
    )
    op.create_index(
        "ix_admin_audit_logs_action", "admin_audit_logs", ["action"], unique=False
    )
    op.create_index(
        "ix_admin_audit_logs_actor_admin_id",
        "admin_audit_logs",
        ["actor_admin_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_admin_audit_logs_actor_admin_id", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_action", table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")

    op.drop_index("ix_delivery_complaints_status", table_name="delivery_complaints")
    op.drop_index("ix_delivery_complaints_rental_id", table_name="delivery_complaints")
    op.drop_index("ix_delivery_complaints_job_id", table_name="delivery_complaints")
    op.drop_table("delivery_complaints")

    op.drop_index("ix_delivery_job_events_job_id", table_name="delivery_job_events")
    op.drop_table("delivery_job_events")

    op.drop_index("ix_delivery_job_otps_purpose", table_name="delivery_job_otps")
    op.drop_index("ix_delivery_job_otps_job_id", table_name="delivery_job_otps")
    op.drop_table("delivery_job_otps")

    op.drop_index("ix_delivery_jobs_status", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_rental_id", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_rental_code", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_offered_to_partner_id", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_leg_type", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_job_code", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_city", table_name="delivery_jobs")
    op.drop_index("ix_delivery_jobs_assigned_partner_id", table_name="delivery_jobs")
    op.drop_table("delivery_jobs")

    op.drop_index("ix_delivery_pricing_configs_code", table_name="delivery_pricing_configs")
    op.drop_index("ix_delivery_pricing_configs_city", table_name="delivery_pricing_configs")
    op.drop_table("delivery_pricing_configs")

    with op.batch_alter_table("rentals") as batch_op:
        batch_op.drop_column("delivery_longitude")
        batch_op.drop_column("delivery_latitude")
        batch_op.drop_column("delivery_address_snapshot")
        batch_op.drop_column("agreed_return_delivery_fee_paise")
        batch_op.drop_column("agreed_pickup_delivery_fee_paise")

    with op.batch_alter_table("negotiation_offers") as batch_op:
        batch_op.drop_column("delivery_longitude")
        batch_op.drop_column("delivery_latitude")
        batch_op.drop_column("delivery_address")
        batch_op.drop_column("return_delivery_fee_paise")
        batch_op.drop_column("pickup_delivery_fee_paise")

    with op.batch_alter_table("delivery_partner_profiles") as batch_op:
        batch_op.drop_constraint(
            "fk_delivery_partner_profiles_approved_by_admin_id_users",
            type_="foreignkey",
        )
        batch_op.drop_column("approved_by_admin_id")
        batch_op.drop_column("approved_at")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("is_available")
        batch_op.drop_column("contact_phone")
        batch_op.drop_column("verification_doc_ref")
        batch_op.drop_column("vehicle_details")
