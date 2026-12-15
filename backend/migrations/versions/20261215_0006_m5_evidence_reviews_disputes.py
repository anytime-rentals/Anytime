"""M5 condition evidence checkpoints, private media uploads, reviews, and disputes.

Revision ID: 20261215_0006
Revises: 20261215_0005
Create Date: 2026-12-15 20:38:00

"""
from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261215_0006"
down_revision: str | Sequence[str] | None = "20261215_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    cfg_table = op.create_table(
        "evidence_requirement_configs",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("min_photo_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("max_photo_count", sa.Integer(), server_default="8", nullable=False),
        sa.Column("max_video_count", sa.Integer(), server_default="2", nullable=False),
        sa.Column(
            "max_file_size_bytes", sa.Integer(), server_default="26214400", nullable=False
        ),
        sa.Column("allowed_mime_types_json", sa.JSON(), nullable=False),
        sa.Column("upload_expiry_seconds", sa.Integer(), server_default="300", nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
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
        sa.CheckConstraint("min_photo_count >= 0", name="ck_evidence_cfg_min_photo"),
        sa.CheckConstraint("max_photo_count >= min_photo_count", name="ck_evidence_cfg_max_photo"),
        sa.CheckConstraint("max_video_count >= 0", name="ck_evidence_cfg_max_video"),
        sa.CheckConstraint("max_file_size_bytes > 0", name="ck_evidence_cfg_max_size"),
        sa.CheckConstraint("upload_expiry_seconds > 0", name="ck_evidence_cfg_upload_ttl"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_requirement_configs_code"),
        "evidence_requirement_configs",
        ["code"],
        unique=True,
    )

    op.bulk_insert(
        cfg_table,
        [
            {
                "id": uuid4(),
                "code": "DEFAULT_EVIDENCE_POLICY",
                "name": "Standard Condition Evidence Policy",
                "min_photo_count": 1,
                "max_photo_count": 8,
                "max_video_count": 2,
                "max_file_size_bytes": 26214400,
                "allowed_mime_types_json": [
                    "image/jpeg",
                    "image/png",
                    "image/webp",
                    "video/mp4",
                    "video/webm",
                    "video/quicktime",
                ],
                "upload_expiry_seconds": 300,
                "is_default": True,
                "is_active": True,
            }
        ],
    )

    op.create_table(
        "rental_evidence_checkpoints",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("config_code", sa.String(length=64), nullable=False),
        sa.Column("owner_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("renter_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exception_reason", sa.String(length=64), nullable=True),
        sa.Column("exception_reported_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("exception_notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["exception_reported_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rental_id", "stage", name="uq_evidence_checkpoints_rental_stage"),
    )
    op.create_index(
        op.f("ix_rental_evidence_checkpoints_rental_id"),
        "rental_evidence_checkpoints",
        ["rental_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_rental_evidence_checkpoints_stage"),
        "rental_evidence_checkpoints",
        ["stage"],
        unique=False,
    )
    op.create_index(
        op.f("ix_rental_evidence_checkpoints_status"),
        "rental_evidence_checkpoints",
        ["status"],
        unique=False,
    )

    op.create_table(
        "rental_evidence",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("checkpoint_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_job_id", sa.Uuid(), nullable=True),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("submitter_role", sa.String(length=24), nullable=False),
        sa.Column("stage", sa.String(length=24), nullable=False),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("object_key", sa.String(length=500), nullable=False),
        sa.Column("safe_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("upload_status", sa.String(length=24), nullable=False),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("condition_notes", sa.Text(), nullable=True),
        sa.Column("accessories_notes", sa.Text(), nullable=True),
        sa.Column("visible_defects_notes", sa.Text(), nullable=True),
        sa.Column("is_append_only", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_locked", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("file_size_bytes >= 0", name="ck_rental_evidence_size_non_negative"),
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["checkpoint_id"], ["rental_evidence_checkpoints.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["delivery_job_id"], ["delivery_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("object_key"),
    )
    for col in (
        "rental_id",
        "checkpoint_id",
        "delivery_job_id",
        "submitted_by_user_id",
        "submitter_role",
        "stage",
        "upload_status",
    ):
        op.create_index(
            op.f(f"ix_rental_evidence_{col}"), "rental_evidence", [col], unique=False
        )

    op.create_table(
        "rental_reviews",
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("reviewee_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_role", sa.String(length=16), nullable=False),
        sa.Column("overall_rating", sa.Integer(), nullable=False),
        sa.Column("condition_rating", sa.Integer(), nullable=True),
        sa.Column("communication_rating", sa.Integer(), nullable=True),
        sa.Column("punctuality_rating", sa.Integer(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(length=24), nullable=False),
        sa.Column("moderated_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("moderation_notes", sa.Text(), nullable=True),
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
        sa.CheckConstraint("reviewer_id <> reviewee_id", name="ck_rental_reviews_no_self"),
        sa.CheckConstraint("overall_rating BETWEEN 1 AND 5", name="ck_rental_reviews_overall"),
        sa.CheckConstraint(
            "condition_rating IS NULL OR condition_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_condition",
        ),
        sa.CheckConstraint(
            "communication_rating IS NULL OR communication_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_communication",
        ),
        sa.CheckConstraint(
            "punctuality_rating IS NULL OR punctuality_rating BETWEEN 1 AND 5",
            name="ck_rental_reviews_punctuality",
        ),
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewee_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["moderated_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rental_id", "reviewer_id", name="uq_rental_reviews_rental_reviewer"),
    )
    for col in ("rental_id", "item_id", "reviewer_id", "reviewee_id", "moderation_status"):
        op.create_index(op.f(f"ix_rental_reviews_{col}"), "rental_reviews", [col], unique=False)

    op.create_table(
        "review_reports",
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("reported_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=100), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["review_id"], ["rental_reviews.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reported_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("review_id", "reported_by_user_id", name="uq_review_report_user"),
    )
    op.create_index(op.f("ix_review_reports_review_id"), "review_reports", ["review_id"], unique=False)
    op.create_index(op.f("ix_review_reports_status"), "review_reports", ["status"], unique=False)

    op.create_table(
        "rental_disputes",
        sa.Column("dispute_code", sa.String(length=32), nullable=False),
        sa.Column("rental_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_job_id", sa.Uuid(), nullable=True),
        sa.Column("opened_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("against_user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("assigned_admin_id", sa.Uuid(), nullable=True),
        sa.Column("internal_admin_notes", sa.Text(), nullable=True),
        sa.Column("additional_info_requested_from", sa.String(length=24), nullable=True),
        sa.Column("additional_info_prompt", sa.Text(), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("resolved_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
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
            "opened_by_user_id <> against_user_id",
            name="ck_rental_disputes_distinct_parties",
        ),
        sa.ForeignKeyConstraint(["rental_id"], ["rentals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["delivery_job_id"], ["delivery_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["opened_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["against_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_rental_disputes_dispute_code"), "rental_disputes", ["dispute_code"], unique=True
    )
    for col in (
        "rental_id",
        "delivery_job_id",
        "opened_by_user_id",
        "against_user_id",
        "category",
        "status",
        "assigned_admin_id",
    ):
        op.create_index(
            op.f(f"ix_rental_disputes_{col}"), "rental_disputes", [col], unique=False
        )

    op.create_table(
        "dispute_messages",
        sa.Column("dispute_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("sender_role", sa.String(length=24), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=False),
        sa.Column("is_internal_admin_note", sa.Boolean(), server_default=sa.false(), nullable=False),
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
        sa.ForeignKeyConstraint(["dispute_id"], ["rental_disputes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_dispute_messages_dispute_id"), "dispute_messages", ["dispute_id"], unique=False
    )

    op.create_table(
        "dispute_evidence",
        sa.Column("dispute_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("attached_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["dispute_id"], ["rental_disputes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["rental_evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attached_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dispute_id", "evidence_id", name="uq_dispute_evidence_pair"),
    )
    op.create_index(
        op.f("ix_dispute_evidence_dispute_id"), "dispute_evidence", ["dispute_id"], unique=False
    )
    op.create_index(
        op.f("ix_dispute_evidence_evidence_id"), "dispute_evidence", ["evidence_id"], unique=False
    )

    op.create_table(
        "dispute_events",
        sa.Column("dispute_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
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
        sa.ForeignKeyConstraint(["dispute_id"], ["rental_disputes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_dispute_events_dispute_id"), "dispute_events", ["dispute_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_dispute_events_dispute_id"), table_name="dispute_events")
    op.drop_table("dispute_events")
    op.drop_index(op.f("ix_dispute_evidence_evidence_id"), table_name="dispute_evidence")
    op.drop_index(op.f("ix_dispute_evidence_dispute_id"), table_name="dispute_evidence")
    op.drop_table("dispute_evidence")
    op.drop_index(op.f("ix_dispute_messages_dispute_id"), table_name="dispute_messages")
    op.drop_table("dispute_messages")
    for col in (
        "assigned_admin_id",
        "status",
        "category",
        "against_user_id",
        "opened_by_user_id",
        "delivery_job_id",
        "rental_id",
        "dispute_code",
    ):
        op.drop_index(op.f(f"ix_rental_disputes_{col}"), table_name="rental_disputes")
    op.drop_table("rental_disputes")
    op.drop_index(op.f("ix_review_reports_status"), table_name="review_reports")
    op.drop_index(op.f("ix_review_reports_review_id"), table_name="review_reports")
    op.drop_table("review_reports")
    for col in ("moderation_status", "reviewee_id", "reviewer_id", "item_id", "rental_id"):
        op.drop_index(op.f(f"ix_rental_reviews_{col}"), table_name="rental_reviews")
    op.drop_table("rental_reviews")
    for col in (
        "upload_status",
        "stage",
        "submitter_role",
        "submitted_by_user_id",
        "delivery_job_id",
        "checkpoint_id",
        "rental_id",
    ):
        op.drop_index(op.f(f"ix_rental_evidence_{col}"), table_name="rental_evidence")
    op.drop_table("rental_evidence")
    op.drop_index(
        op.f("ix_rental_evidence_checkpoints_status"),
        table_name="rental_evidence_checkpoints",
    )
    op.drop_index(
        op.f("ix_rental_evidence_checkpoints_stage"),
        table_name="rental_evidence_checkpoints",
    )
    op.drop_index(
        op.f("ix_rental_evidence_checkpoints_rental_id"),
        table_name="rental_evidence_checkpoints",
    )
    op.drop_table("rental_evidence_checkpoints")
    op.drop_index(
        op.f("ix_evidence_requirement_configs_code"),
        table_name="evidence_requirement_configs",
    )
    op.drop_table("evidence_requirement_configs")
