"""Add trust, verification, reputation, chat, notifications, and security tables.

Revision ID: 20261216_0010
Revises: 20261215_0009
Create Date: 2026-12-16 13:38:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261216_0010"
down_revision: str | Sequence[str] | None = "20261215_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("email_verified", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(
            sa.Column("phone_verified", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(
            sa.Column(
                "failed_login_attempts",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("suspension_reason", sa.String(length=255), nullable=True)
        )
        batch_op.add_column(sa.Column("suspended_by_admin_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column("deletion_requested_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("deletion_reason", sa.String(length=255), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_users_suspended_by_admin",
            "users",
            ["suspended_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.execute("UPDATE users SET email_verified = is_verified WHERE is_verified = true")

    with op.batch_alter_table("user_profiles") as batch_op:
        batch_op.add_column(
            sa.Column("avatar_thumb_url", sa.String(length=500), nullable=True)
        )
        batch_op.add_column(
            sa.Column("preferred_city", sa.String(length=100), nullable=True)
        )
        batch_op.add_column(sa.Column("preferred_lat", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("preferred_lng", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "show_neighborhood_publicly",
                sa.Boolean(),
                server_default=sa.true(),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "allow_public_reviews",
                sa.Boolean(),
                server_default=sa.true(),
                nullable=False,
            )
        )

    with op.batch_alter_table("user_roles") as batch_op:
        batch_op.add_column(sa.Column("admin_scope", sa.String(length=32), nullable=True))

    op.execute(
        "UPDATE user_roles SET admin_scope = 'SUPER_ADMIN' "
        "WHERE role = 'ADMIN' AND admin_scope IS NULL"
    )

    with op.batch_alter_table("auth_sessions") as batch_op:
        batch_op.add_column(
            sa.Column("previous_refresh_token_hash", sa.String(length=128), nullable=True)
        )
        batch_op.add_column(sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("revoked_reason", sa.String(length=64), nullable=True))
        batch_op.create_index(
            "ix_auth_sessions_prev_refresh_hash",
            ["previous_refresh_token_hash"],
            unique=False,
        )

    with op.batch_alter_table("admin_audit_logs") as batch_op:
        batch_op.alter_column("actor_admin_id", existing_type=sa.Uuid(), nullable=True)
        batch_op.add_column(sa.Column("permission_scope", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("reason", sa.Text(), nullable=True))

    # Recreate actor_admin_id FK with SET NULL cleanly on PostgreSQL (kept compatible in SQLite)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        inspector = sa.inspect(bind)
        for fk in inspector.get_foreign_keys("admin_audit_logs"):
            if fk.get("constrained_columns") == ["actor_admin_id"] and fk.get("name"):
                op.drop_constraint(fk["name"], "admin_audit_logs", type_="foreignkey")
        op.create_foreign_key(
            "fk_admin_audit_logs_actor_admin_id",
            "admin_audit_logs",
            "users",
            ["actor_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("rental_reviews") as batch_op:
        batch_op.alter_column("item_id", existing_type=sa.Uuid(), nullable=True)
        batch_op.alter_column(
            "reviewer_role",
            existing_type=sa.String(length=16),
            type_=sa.String(length=24),
            nullable=False,
        )
        batch_op.add_column(sa.Column("delivery_job_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "reviewee_role",
                sa.String(length=24),
                server_default="OWNER",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("accuracy_rating", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("item_care_rating", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("timeliness_rating", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("professionalism_rating", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("item_handling_rating", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_rental_reviews_delivery_job",
            "delivery_jobs",
            ["delivery_job_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_rental_reviews_delivery_job", ["delivery_job_id"], unique=False)
        batch_op.create_index("ix_rental_reviews_reviewee_role", ["reviewee_role"], unique=False)
        batch_op.drop_constraint("uq_rental_reviews_rental_reviewer", type_="unique")
        batch_op.create_unique_constraint(
            "uq_rental_reviews_rental_reviewer_role",
            ["rental_id", "reviewer_id", "reviewee_role"],
        )
        batch_op.create_check_constraint(
            "ck_rental_reviews_accuracy",
            "accuracy_rating IS NULL OR accuracy_rating BETWEEN 1 AND 5",
        )
        batch_op.create_check_constraint(
            "ck_rental_reviews_item_care",
            "item_care_rating IS NULL OR item_care_rating BETWEEN 1 AND 5",
        )
        batch_op.create_check_constraint(
            "ck_rental_reviews_timeliness",
            "timeliness_rating IS NULL OR timeliness_rating BETWEEN 1 AND 5",
        )
        batch_op.create_check_constraint(
            "ck_rental_reviews_professionalism",
            "professionalism_rating IS NULL OR professionalism_rating BETWEEN 1 AND 5",
        )
        batch_op.create_check_constraint(
            "ck_rental_reviews_item_handling",
            "item_handling_rating IS NULL OR item_handling_rating BETWEEN 1 AND 5",
        )

    op.execute(
        "UPDATE rental_reviews SET reviewee_role = "
        "CASE WHEN reviewer_role = 'OWNER' THEN 'RENTER' ELSE 'OWNER' END"
    )

    op.create_table(
        "user_verifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("verification_scope", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=True),
        sa.Column("document_object_key", sa.String(length=500), nullable=True),
        sa.Column("document_mime_type", sa.String(length=128), nullable=True),
        sa.Column("document_size_bytes", sa.Integer(), nullable=True),
        sa.Column("submitted_note", sa.String(length=500), nullable=True),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("reviewer_admin_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_verifications_user_id", "user_verifications", ["user_id"])
    op.create_index("ix_user_verifications_scope", "user_verifications", ["verification_scope"])
    op.create_index("ix_user_verifications_status", "user_verifications", ["status"])
    op.create_index(
        "ix_user_verifications_user_scope",
        "user_verifications",
        ["user_id", "verification_scope"],
    )

    op.create_table(
        "user_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("notify_rentals", sa.Boolean(), nullable=False),
        sa.Column("notify_negotiations", sa.Boolean(), nullable=False),
        sa.Column("notify_chat", sa.Boolean(), nullable=False),
        sa.Column("notify_delivery", sa.Boolean(), nullable=False),
        sa.Column("notify_reviews", sa.Boolean(), nullable=False),
        sa.Column("notify_verifications", sa.Boolean(), nullable=False),
        sa.Column("notify_disputes", sa.Boolean(), nullable=False),
        sa.Column("show_read_receipts", sa.Boolean(), nullable=False),
        sa.Column("quiet_mode_enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"])

    op.create_table(
        "data_export_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("bundle_json", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_export_requests_user_id", "data_export_requests", ["user_id"])

    op.create_table(
        "delivery_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("delivery_job_id", sa.Uuid(), nullable=False),
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("renter_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_partner_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_last_read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("renter_last_read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("partner_last_read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("blocked_user_ids_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["delivery_job_id"], ["delivery_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["renter_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_partner_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("delivery_job_id"),
    )
    op.create_index(
        "ix_delivery_conversations_job_id",
        "delivery_conversations",
        ["delivery_job_id"],
    )
    op.create_index("ix_delivery_conversations_rental_id", "delivery_conversations", ["rental_id"])
    op.create_index(
        "ix_delivery_conversations_partner",
        "delivery_conversations",
        ["assigned_partner_id"],
    )

    op.create_table(
        "delivery_chat_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("sender_role", sa.String(length=24), nullable=False),
        sa.Column("message_type", sa.String(length=24), nullable=False),
        sa.Column("body", sa.String(length=1000), nullable=False),
        sa.Column("client_message_id", sa.String(length=64), nullable=True),
        sa.Column("is_quick_reply", sa.Boolean(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["delivery_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "conversation_id",
            "sender_id",
            "client_message_id",
            name="uq_delivery_chat_messages_idempotent",
        ),
    )
    op.create_index(
        "ix_delivery_chat_messages_conv_created",
        "delivery_chat_messages",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "delivery_chat_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("reported_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=100), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("block_chat", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["delivery_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["message_id"], ["delivery_chat_messages.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["reported_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_delivery_chat_reports_status", "delivery_chat_reports", ["status"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.String(length=500), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=True),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("dedupe_key", sa.String(length=120), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_user_dedupe"),
    )
    op.create_index(
        "ix_notifications_user_read_created",
        "notifications",
        ["user_id", "is_read", "created_at"],
    )

    op.create_table(
        "security_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_security_events_type_created",
        "security_events",
        ["event_type", "created_at"],
    )
    op.create_index("ix_security_events_user_id", "security_events", ["user_id"])


def downgrade() -> None:
    op.drop_table("security_events")
    op.drop_table("notifications")
    op.drop_table("delivery_chat_reports")
    op.drop_table("delivery_chat_messages")
    op.drop_table("delivery_conversations")
    op.drop_table("data_export_requests")
    op.drop_table("user_preferences")
    op.drop_table("user_verifications")

    with op.batch_alter_table("rental_reviews") as batch_op:
        batch_op.drop_constraint("ck_rental_reviews_item_handling", type_="check")
        batch_op.drop_constraint("ck_rental_reviews_professionalism", type_="check")
        batch_op.drop_constraint("ck_rental_reviews_timeliness", type_="check")
        batch_op.drop_constraint("ck_rental_reviews_item_care", type_="check")
        batch_op.drop_constraint("ck_rental_reviews_accuracy", type_="check")
        batch_op.drop_constraint("uq_rental_reviews_rental_reviewer_role", type_="unique")
        batch_op.create_unique_constraint(
            "uq_rental_reviews_rental_reviewer",
            ["rental_id", "reviewer_id"],
        )
        batch_op.drop_index("ix_rental_reviews_reviewee_role")
        batch_op.drop_index("ix_rental_reviews_delivery_job")
        batch_op.drop_constraint("fk_rental_reviews_delivery_job", type_="foreignkey")
        batch_op.drop_column("moderated_at")
        batch_op.drop_column("item_handling_rating")
        batch_op.drop_column("professionalism_rating")
        batch_op.drop_column("timeliness_rating")
        batch_op.drop_column("item_care_rating")
        batch_op.drop_column("accuracy_rating")
        batch_op.drop_column("reviewee_role")
        batch_op.drop_column("delivery_job_id")
        batch_op.alter_column("item_id", existing_type=sa.Uuid(), nullable=False)

    with op.batch_alter_table("admin_audit_logs") as batch_op:
        batch_op.drop_column("reason")
        batch_op.drop_column("permission_scope")

    with op.batch_alter_table("auth_sessions") as batch_op:
        batch_op.drop_index("ix_auth_sessions_prev_refresh_hash")
        batch_op.drop_column("revoked_reason")
        batch_op.drop_column("rotated_at")
        batch_op.drop_column("last_used_at")
        batch_op.drop_column("previous_refresh_token_hash")

    with op.batch_alter_table("user_roles") as batch_op:
        batch_op.drop_column("admin_scope")

    with op.batch_alter_table("user_profiles") as batch_op:
        batch_op.drop_column("allow_public_reviews")
        batch_op.drop_column("show_neighborhood_publicly")
        batch_op.drop_column("preferred_lng")
        batch_op.drop_column("preferred_lat")
        batch_op.drop_column("preferred_city")
        batch_op.drop_column("avatar_thumb_url")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("fk_users_suspended_by_admin", type_="foreignkey")
        batch_op.drop_column("deletion_reason")
        batch_op.drop_column("deletion_requested_at")
        batch_op.drop_column("suspended_by_admin_id")
        batch_op.drop_column("suspension_reason")
        batch_op.drop_column("suspended_at")
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
        batch_op.drop_column("phone_verified")
        batch_op.drop_column("email_verified")
