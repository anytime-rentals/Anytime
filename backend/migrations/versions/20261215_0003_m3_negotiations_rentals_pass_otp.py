"""M3 negotiation, rentals, Rental ID, Rental Pass, OTPs, and lifecycle events.

Revision ID: 20261215_0003
Revises: 20261215_0002
Create Date: 2026-12-15 17:26:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0003"
down_revision: str | Sequence[str] | None = "20261215_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rental_negotiations",
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("renter_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_offer_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_rental_id", sa.Uuid(), nullable=True),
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
            "owner_id <> renter_id",
            name="ck_rental_negotiations_owner_not_renter",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_rental_negotiations_item_id_items",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_rental_negotiations_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["renter_id"],
            ["users.id"],
            name="fk_rental_negotiations_renter_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rental_negotiations"),
        sa.UniqueConstraint(
            "confirmed_rental_id",
            name="uq_rental_negotiations_confirmed_rental_id",
        ),
    )
    op.create_index(
        "ix_rental_negotiations_expires_at",
        "rental_negotiations",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_rental_negotiations_item_id",
        "rental_negotiations",
        ["item_id"],
        unique=False,
    )
    op.create_index(
        "ix_rental_negotiations_owner_id",
        "rental_negotiations",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_rental_negotiations_renter_id",
        "rental_negotiations",
        ["renter_id"],
        unique=False,
    )
    op.create_index(
        "ix_rental_negotiations_status",
        "rental_negotiations",
        ["status"],
        unique=False,
    )

    op.create_table(
        "negotiation_offers",
        sa.Column("negotiation_id", sa.Uuid(), nullable=False),
        sa.Column("offered_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("offer_number", sa.Integer(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("daily_rate_paise", sa.Integer(), nullable=False),
        sa.Column("total_rental_paise", sa.Integer(), nullable=False),
        sa.Column("security_deposit_paise", sa.Integer(), nullable=False),
        sa.Column("pickup_mode", sa.String(length=16), nullable=False),
        sa.Column("return_mode", sa.String(length=16), nullable=False),
        sa.Column("terms_note", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.CheckConstraint("end_at > start_at", name="ck_negotiation_offers_offer_window_valid"),
        sa.CheckConstraint(
            "daily_rate_paise > 0",
            name="ck_negotiation_offers_offer_daily_rate_positive",
        ),
        sa.CheckConstraint(
            "total_rental_paise > 0",
            name="ck_negotiation_offers_offer_total_positive",
        ),
        sa.CheckConstraint(
            "security_deposit_paise >= 0",
            name="ck_negotiation_offers_offer_deposit_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["negotiation_id"],
            ["rental_negotiations.id"],
            name="fk_negotiation_offers_negotiation_id_rental_negotiations",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["offered_by_user_id"],
            ["users.id"],
            name="fk_negotiation_offers_offered_by_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_negotiation_offers"),
        sa.UniqueConstraint(
            "negotiation_id",
            "offer_number",
            name="uq_negotiation_offers_neg_number",
        ),
    )
    op.create_index(
        "ix_negotiation_offers_negotiation_id",
        "negotiation_offers",
        ["negotiation_id"],
        unique=False,
    )
    op.create_index(
        "ix_negotiation_offers_status",
        "negotiation_offers",
        ["status"],
        unique=False,
    )

    op.create_table(
        "negotiation_messages",
        sa.Column("negotiation_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=True),
        sa.Column("message_text", sa.Text(), nullable=False),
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
            ["negotiation_id"],
            ["rental_negotiations.id"],
            name="fk_negotiation_messages_negotiation_id_rental_negotiations",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["offer_id"],
            ["negotiation_offers.id"],
            name="fk_negotiation_messages_offer_id_negotiation_offers",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["users.id"],
            name="fk_negotiation_messages_sender_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_negotiation_messages"),
    )
    op.create_index(
        "ix_negotiation_messages_negotiation_id",
        "negotiation_messages",
        ["negotiation_id"],
        unique=False,
    )

    op.create_table(
        "rentals",
        sa.Column("rental_code", sa.String(length=32), nullable=False),
        sa.Column("negotiation_id", sa.Uuid(), nullable=False),
        sa.Column("accepted_offer_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("renter_id", sa.Uuid(), nullable=False),
        sa.Column("item_title_snapshot", sa.String(length=160), nullable=False),
        sa.Column("item_category_snapshot", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("agreed_daily_rate_paise", sa.Integer(), nullable=False),
        sa.Column("agreed_total_rental_paise", sa.Integer(), nullable=False),
        sa.Column("agreed_deposit_paise", sa.Integer(), nullable=False),
        sa.Column("agreed_terms_note", sa.Text(), nullable=True),
        sa.Column("pickup_mode", sa.String(length=16), nullable=False),
        sa.Column("return_mode", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pickup_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_user_id", sa.Uuid(), nullable=True),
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
        sa.CheckConstraint("end_at > start_at", name="ck_rentals_rental_window_valid"),
        sa.CheckConstraint(
            "owner_id <> renter_id",
            name="ck_rentals_rental_owner_not_renter",
        ),
        sa.CheckConstraint(
            "agreed_daily_rate_paise > 0",
            name="ck_rentals_rental_daily_rate_positive",
        ),
        sa.CheckConstraint(
            "agreed_total_rental_paise > 0",
            name="ck_rentals_rental_total_positive",
        ),
        sa.CheckConstraint(
            "agreed_deposit_paise >= 0",
            name="ck_rentals_rental_deposit_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_offer_id"],
            ["negotiation_offers.id"],
            name="fk_rentals_accepted_offer_id_negotiation_offers",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_user_id"],
            ["users.id"],
            name="fk_rentals_cancelled_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_rentals_item_id_items",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["negotiation_id"],
            ["rental_negotiations.id"],
            name="fk_rentals_negotiation_id_rental_negotiations",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_rentals_owner_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["renter_id"],
            ["users.id"],
            name="fk_rentals_renter_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rentals"),
        sa.UniqueConstraint("negotiation_id", name="uq_rentals_negotiation_id"),
    )
    op.create_index("ix_rentals_item_id", "rentals", ["item_id"], unique=False)
    op.create_index("ix_rentals_owner_id", "rentals", ["owner_id"], unique=False)
    op.create_index("ix_rentals_rental_code", "rentals", ["rental_code"], unique=True)
    op.create_index("ix_rentals_renter_id", "rentals", ["renter_id"], unique=False)
    op.create_index("ix_rentals_status", "rentals", ["status"], unique=False)

    op.create_table(
        "rental_passes",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("pass_token_hash", sa.String(length=128), nullable=False),
        sa.Column("pass_nonce", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(length=255), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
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
            ["rental_id"],
            ["rentals.id"],
            name="fk_rental_passes_rental_id_rentals",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rental_passes"),
        sa.UniqueConstraint("rental_id", name="uq_rental_passes_rental_id"),
    )
    op.create_index(
        "ix_rental_passes_pass_token_hash",
        "rental_passes",
        ["pass_token_hash"],
        unique=True,
    )

    op.create_table(
        "rental_otps",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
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
            name="fk_rental_otps_issued_by_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rental_id"],
            ["rentals.id"],
            name="fk_rental_otps_rental_id_rentals",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_rental_otps_verified_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rental_otps"),
    )
    op.create_index("ix_rental_otps_purpose", "rental_otps", ["purpose"], unique=False)
    op.create_index("ix_rental_otps_rental_id", "rental_otps", ["rental_id"], unique=False)

    op.create_table(
        "rental_events",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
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
            name="fk_rental_events_actor_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["rental_id"],
            ["rentals.id"],
            name="fk_rental_events_rental_id_rentals",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rental_events"),
    )
    op.create_index("ix_rental_events_rental_id", "rental_events", ["rental_id"], unique=False)

    with op.batch_alter_table("item_availability_blocks") as batch_op:
        batch_op.add_column(sa.Column("rental_id", sa.Uuid(), nullable=True))
        batch_op.create_index(
            "ix_item_availability_blocks_rental_id",
            ["rental_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_item_availability_blocks_rental_id_rentals",
            "rentals",
            ["rental_id"],
            ["id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    with op.batch_alter_table("item_availability_blocks") as batch_op:
        batch_op.drop_constraint(
            "fk_item_availability_blocks_rental_id_rentals",
            type_="foreignkey",
        )
        batch_op.drop_index("ix_item_availability_blocks_rental_id")
        batch_op.drop_column("rental_id")

    op.drop_index("ix_rental_events_rental_id", table_name="rental_events")
    op.drop_table("rental_events")

    op.drop_index("ix_rental_otps_rental_id", table_name="rental_otps")
    op.drop_index("ix_rental_otps_purpose", table_name="rental_otps")
    op.drop_table("rental_otps")

    op.drop_index("ix_rental_passes_pass_token_hash", table_name="rental_passes")
    op.drop_table("rental_passes")

    op.drop_index("ix_rentals_status", table_name="rentals")
    op.drop_index("ix_rentals_renter_id", table_name="rentals")
    op.drop_index("ix_rentals_rental_code", table_name="rentals")
    op.drop_index("ix_rentals_owner_id", table_name="rentals")
    op.drop_index("ix_rentals_item_id", table_name="rentals")
    op.drop_table("rentals")

    op.drop_index(
        "ix_negotiation_messages_negotiation_id",
        table_name="negotiation_messages",
    )
    op.drop_table("negotiation_messages")

    op.drop_index("ix_negotiation_offers_status", table_name="negotiation_offers")
    op.drop_index("ix_negotiation_offers_negotiation_id", table_name="negotiation_offers")
    op.drop_table("negotiation_offers")

    op.drop_index("ix_rental_negotiations_status", table_name="rental_negotiations")
    op.drop_index("ix_rental_negotiations_renter_id", table_name="rental_negotiations")
    op.drop_index("ix_rental_negotiations_owner_id", table_name="rental_negotiations")
    op.drop_index("ix_rental_negotiations_item_id", table_name="rental_negotiations")
    op.drop_index("ix_rental_negotiations_expires_at", table_name="rental_negotiations")
    op.drop_table("rental_negotiations")
