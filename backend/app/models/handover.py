from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import HandoverVerificationStatus
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class HandoverVerification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unified In-App Handover Code verification record for physical M3/M4 handovers."""

    __tablename__ = "handover_verifications"
    __table_args__ = (
        CheckConstraint(
            "giver_user_id <> receiver_user_id",
            name="ck_handover_distinct_parties",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_handover_attempt_non_negative"),
        CheckConstraint("max_attempts > 0", name="ck_handover_max_attempts_positive"),
    )

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    delivery_job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    handover_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    giver_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    receiver_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    code_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    cooldown_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        default=HandoverVerificationStatus.PENDING.value,
        index=True,
        nullable=False,
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    invalidated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rental = relationship("Rental", back_populates="handover_verifications")
    delivery_job = relationship("DeliveryJob", back_populates="handover_verifications")
    giver = relationship("User", foreign_keys=[giver_user_id])
    receiver = relationship("User", foreign_keys=[receiver_user_id])
