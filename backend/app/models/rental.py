from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import NegotiationStatus, OfferStatus, RentalStatus
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class RentalNegotiation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Private negotiation thread between a Renter and Item Owner."""

    __tablename__ = "rental_negotiations"
    __table_args__ = (
        CheckConstraint("owner_id <> renter_id", name="owner_not_renter"),
    )

    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    renter_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=NegotiationStatus.REQUESTED.value,
        index=True,
        nullable=False,
    )
    current_offer_id: Mapped[UUID | None] = mapped_column(nullable=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    confirmed_rental_id: Mapped[UUID | None] = mapped_column(
        unique=True,
        nullable=True,
    )

    item = relationship("Item")
    owner = relationship("User", foreign_keys=[owner_id])
    renter = relationship("User", foreign_keys=[renter_id])
    offers: Mapped[list["NegotiationOffer"]] = relationship(
        back_populates="negotiation",
        cascade="all, delete-orphan",
        order_by="NegotiationOffer.offer_number.asc()",
    )
    messages: Mapped[list["NegotiationMessage"]] = relationship(
        back_populates="negotiation",
        cascade="all, delete-orphan",
        order_by="NegotiationMessage.created_at.asc()",
    )


class NegotiationOffer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable offer or counter-offer record inside a negotiation."""

    __tablename__ = "negotiation_offers"
    __table_args__ = (
        UniqueConstraint(
            "negotiation_id",
            "offer_number",
            name="uq_negotiation_offers_neg_number",
        ),
        CheckConstraint("end_at > start_at", name="offer_window_valid"),
        CheckConstraint("daily_rate_paise > 0", name="offer_daily_rate_positive"),
        CheckConstraint("total_rental_paise > 0", name="offer_total_positive"),
        CheckConstraint("security_deposit_paise >= 0", name="offer_deposit_non_negative"),
    )

    negotiation_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_negotiations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    offered_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    offer_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    daily_rate_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    total_rental_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    security_deposit_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    pickup_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    return_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    pickup_delivery_fee_paise: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    return_delivery_fee_paise: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    delivery_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    delivery_latitude: Mapped[float | None] = mapped_column(nullable=True)
    delivery_longitude: Mapped[float | None] = mapped_column(nullable=True)
    terms_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        default=OfferStatus.PENDING.value,
        index=True,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    negotiation: Mapped["RentalNegotiation"] = relationship(back_populates="offers")


class NegotiationMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Discussion message linked to a rental negotiation thread."""

    __tablename__ = "negotiation_messages"

    negotiation_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_negotiations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    offer_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("negotiation_offers.id", ondelete="SET NULL"),
        nullable=True,
    )
    message_text: Mapped[str] = mapped_column(Text, nullable=False)

    negotiation: Mapped["RentalNegotiation"] = relationship(back_populates="messages")


class Rental(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Confirmed rental agreement with immutable snapshot and unique Rental ID."""

    __tablename__ = "rentals"
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="rental_window_valid"),
        CheckConstraint("owner_id <> renter_id", name="rental_owner_not_renter"),
        CheckConstraint("agreed_daily_rate_paise > 0", name="rental_daily_rate_positive"),
        CheckConstraint("agreed_total_rental_paise > 0", name="rental_total_positive"),
        CheckConstraint("agreed_deposit_paise >= 0", name="rental_deposit_non_negative"),
    )

    rental_code: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False,
    )
    negotiation_id: Mapped[UUID] = mapped_column(
        ForeignKey("rental_negotiations.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    accepted_offer_id: Mapped[UUID] = mapped_column(
        ForeignKey("negotiation_offers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    item_id: Mapped[UUID] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    renter_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )

    item_title_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    item_category_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    agreed_daily_rate_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    agreed_total_rental_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    agreed_deposit_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    agreed_terms_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    pickup_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    return_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    agreed_pickup_delivery_fee_paise: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    agreed_return_delivery_fee_paise: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    delivery_address_snapshot: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    delivery_latitude: Mapped[float | None] = mapped_column(nullable=True)
    delivery_longitude: Mapped[float | None] = mapped_column(nullable=True)

    status: Mapped[str] = mapped_column(
        String(32),
        default=RentalStatus.CONFIRMED.value,
        index=True,
        nullable=False,
    )
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    return_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    item = relationship("Item")
    owner = relationship("User", foreign_keys=[owner_id])
    renter = relationship("User", foreign_keys=[renter_id])
    rental_pass: Mapped["RentalPass | None"] = relationship(
        back_populates="rental",
        uselist=False,
        cascade="all, delete-orphan",
    )
    otps: Mapped[list["RentalOtp"]] = relationship(
        back_populates="rental",
        cascade="all, delete-orphan",
    )
    events: Mapped[list["RentalEvent"]] = relationship(
        back_populates="rental",
        cascade="all, delete-orphan",
        order_by="RentalEvent.created_at.asc()",
    )


class RentalPass(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Hashed Rental Pass credential linked to a confirmed rental."""

    __tablename__ = "rental_passes"

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    pass_token_hash: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    pass_nonce: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rental: Mapped["Rental"] = relationship(back_populates="rental_pass")


class RentalOtp(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Hashed, attempt-limited, single-use OTP for pickup handover and return."""

    __tablename__ = "rental_otps"

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    purpose: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    otp_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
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
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    invalidated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rental: Mapped["Rental"] = relationship(back_populates="otps")


class RentalEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Auditable lifecycle history entry for a rental."""

    __tablename__ = "rental_events"

    rental_id: Mapped[UUID] = mapped_column(
        ForeignKey("rentals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    rental: Mapped["Rental"] = relationship(back_populates="events")
