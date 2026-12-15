"""Replace handover OTPs with In-App Handover Codes and scope OTPs strictly to Auth.

Revision ID: 20261215_0005
Revises: 20261215_0004
Create Date: 2026-12-15 17:51:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0005"
down_revision: str | Sequence[str] | None = "20261215_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_otps",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("otp_salt", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint(
            "purpose IN ('REGISTRATION_VERIFICATION', 'LOGIN_VERIFICATION')",
            name="ck_auth_otps_purpose_auth_only",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_auth_otps_attempt_non_negative"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auth_otps_user_id"), "auth_otps", ["user_id"], unique=False)
    op.create_index(op.f("ix_auth_otps_purpose"), "auth_otps", ["purpose"], unique=False)

    op.create_table(
        "handover_verifications",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_job_id", sa.Uuid(), nullable=True),
        sa.Column("handover_type", sa.String(length=40), nullable=False),
        sa.Column("giver_user_id", sa.Uuid(), nullable=False),
        sa.Column("receiver_user_id", sa.Uuid(), nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("code_salt", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint(
            "giver_user_id <> receiver_user_id",
            name="ck_handover_distinct_parties",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_handover_attempt_non_negative"),
        sa.CheckConstraint("max_attempts > 0", name="ck_handover_max_attempts_positive"),
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["delivery_job_id"], ["delivery_jobs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["giver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["receiver_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_handover_verifications_rental_id"),
        "handover_verifications",
        ["rental_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_handover_verifications_delivery_job_id"),
        "handover_verifications",
        ["delivery_job_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_handover_verifications_handover_type"),
        "handover_verifications",
        ["handover_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_handover_verifications_giver_user_id"),
        "handover_verifications",
        ["giver_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_handover_verifications_receiver_user_id"),
        "handover_verifications",
        ["receiver_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_handover_verifications_status"),
        "handover_verifications",
        ["status"],
        unique=False,
    )

    # Preserve historical M3/M4 OTP verification audit records into handover_verifications
    # without deleting the legacy rental_otps / delivery_job_otps tables.
    # Unverified legacy OTPs are marked CANCELLED so legacy OTPs cannot be used for handovers.
    op.execute(
        """
        INSERT INTO handover_verifications (
            id,
            rental_id,
            delivery_job_id,
            handover_type,
            giver_user_id,
            receiver_user_id,
            code_hash,
            code_salt,
            expires_at,
            attempt_count,
            max_attempts,
            last_attempt_at,
            cooldown_until,
            status,
            verified_at,
            invalidated_at,
            created_at,
            updated_at
        )
        SELECT
            ro.id,
            ro.rental_id,
            NULL,
            CASE WHEN ro.purpose = 'PICKUP' THEN 'SELF_PICKUP' ELSE 'SELF_RETURN' END,
            CASE WHEN ro.purpose = 'PICKUP' THEN r.owner_id ELSE r.renter_id END,
            CASE WHEN ro.purpose = 'PICKUP' THEN r.renter_id ELSE r.owner_id END,
            ro.otp_hash,
            ro.otp_salt,
            ro.expires_at,
            ro.attempt_count,
            ro.max_attempts,
            ro.last_attempt_at,
            ro.cooldown_until,
            CASE
                WHEN ro.verified_at IS NOT NULL THEN 'VERIFIED'
                WHEN ro.invalidated_at IS NOT NULL THEN 'SUPERSEDED'
                ELSE 'CANCELLED'
            END,
            ro.verified_at,
            COALESCE(ro.invalidated_at, ro.verified_at, CURRENT_TIMESTAMP),
            ro.created_at,
            ro.updated_at
        FROM rental_otps ro
        JOIN rentals r ON r.id = ro.rental_id
        """
    )

    op.execute(
        """
        INSERT INTO handover_verifications (
            id,
            rental_id,
            delivery_job_id,
            handover_type,
            giver_user_id,
            receiver_user_id,
            code_hash,
            code_salt,
            expires_at,
            attempt_count,
            max_attempts,
            last_attempt_at,
            cooldown_until,
            status,
            verified_at,
            invalidated_at,
            created_at,
            updated_at
        )
        SELECT
            djo.id,
            dj.rental_id,
            djo.job_id,
            CASE
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'COLLECTION'
                    THEN 'DELIVERY_PICKUP_COLLECTION'
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'DELIVERY'
                    THEN 'DELIVERY_PICKUP_DROPOFF'
                WHEN dj.leg_type = 'RETURN' AND djo.purpose = 'COLLECTION'
                    THEN 'DELIVERY_RETURN_COLLECTION'
                ELSE 'DELIVERY_RETURN_DROPOFF'
            END,
            CASE
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'COLLECTION' THEN r.owner_id
                WHEN dj.leg_type = 'RETURN' AND djo.purpose = 'COLLECTION' THEN r.renter_id
                ELSE COALESCE(dj.assigned_partner_id, djo.verified_by_user_id, r.owner_id)
            END,
            CASE
                WHEN djo.purpose = 'COLLECTION'
                    THEN COALESCE(dj.assigned_partner_id, djo.verified_by_user_id, r.renter_id)
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'DELIVERY' THEN r.renter_id
                ELSE r.owner_id
            END,
            djo.otp_hash,
            djo.otp_salt,
            djo.expires_at,
            djo.attempt_count,
            djo.max_attempts,
            djo.last_attempt_at,
            djo.cooldown_until,
            CASE
                WHEN djo.verified_at IS NOT NULL THEN 'VERIFIED'
                WHEN djo.invalidated_at IS NOT NULL THEN 'SUPERSEDED'
                ELSE 'CANCELLED'
            END,
            djo.verified_at,
            COALESCE(djo.invalidated_at, djo.verified_at, CURRENT_TIMESTAMP),
            djo.created_at,
            djo.updated_at
        FROM delivery_job_otps djo
        JOIN delivery_jobs dj ON dj.id = djo.job_id
        JOIN rentals r ON r.id = dj.rental_id
        WHERE (
            CASE
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'COLLECTION' THEN r.owner_id
                WHEN dj.leg_type = 'RETURN' AND djo.purpose = 'COLLECTION' THEN r.renter_id
                ELSE COALESCE(dj.assigned_partner_id, djo.verified_by_user_id, r.owner_id)
            END
        ) <> (
            CASE
                WHEN djo.purpose = 'COLLECTION'
                    THEN COALESCE(dj.assigned_partner_id, djo.verified_by_user_id, r.renter_id)
                WHEN dj.leg_type = 'PICKUP' AND djo.purpose = 'DELIVERY' THEN r.renter_id
                ELSE r.owner_id
            END
        )
        """
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_handover_verifications_status"), table_name="handover_verifications"
    )
    op.drop_index(
        op.f("ix_handover_verifications_receiver_user_id"),
        table_name="handover_verifications",
    )
    op.drop_index(
        op.f("ix_handover_verifications_giver_user_id"),
        table_name="handover_verifications",
    )
    op.drop_index(
        op.f("ix_handover_verifications_handover_type"),
        table_name="handover_verifications",
    )
    op.drop_index(
        op.f("ix_handover_verifications_delivery_job_id"),
        table_name="handover_verifications",
    )
    op.drop_index(
        op.f("ix_handover_verifications_rental_id"),
        table_name="handover_verifications",
    )
    op.drop_table("handover_verifications")
    op.drop_index(op.f("ix_auth_otps_purpose"), table_name="auth_otps")
    op.drop_index(op.f("ix_auth_otps_user_id"), table_name="auth_otps")
    op.drop_table("auth_otps")
