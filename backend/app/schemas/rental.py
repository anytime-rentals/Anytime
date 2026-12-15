from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.core.enums import (
    FulfillmentMode,
    NegotiationStatus,
    OfferStatus,
    RentalEventType,
    RentalOtpPurpose,
    RentalStatus,
)


class RentalRequestCreate(BaseModel):
    """Renter creates a new rental request + initial offer for a listing."""

    item_id: UUID
    start_at: datetime
    end_at: datetime
    proposed_daily_rate_paise: int | None = Field(default=None, gt=0)
    proposed_deposit_paise: int | None = Field(default=None, ge=0)
    pickup_mode: FulfillmentMode = FulfillmentMode.SELF
    return_mode: FulfillmentMode = FulfillmentMode.SELF
    delivery_address: str | None = Field(default=None, max_length=500)
    delivery_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    delivery_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    terms_note: str | None = Field(default=None, max_length=1000)
    initial_message: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_window(self) -> "RentalRequestCreate":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class CounterOfferCreate(BaseModel):
    """Counter-offer submitted by the counterparty inside an open negotiation."""

    start_at: datetime | None = None
    end_at: datetime | None = None
    daily_rate_paise: int = Field(gt=0)
    security_deposit_paise: int = Field(ge=0)
    pickup_mode: FulfillmentMode
    return_mode: FulfillmentMode
    delivery_address: str | None = Field(default=None, max_length=500)
    delivery_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    delivery_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    terms_note: str | None = Field(default=None, max_length=1000)
    message_text: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_dates_if_supplied(self) -> "CounterOfferCreate":
        if (self.start_at is None) != (self.end_at is None):
            raise ValueError("start_at and end_at must be provided together.")
        if self.start_at is not None and self.end_at is not None and self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class NegotiationMessageCreate(BaseModel):
    """Send a text message inside an active negotiation thread."""

    message_text: str = Field(min_length=1, max_length=2000)


class NegotiationRejectRequest(BaseModel):
    """Optional reason when rejecting a negotiation."""

    reason: str | None = Field(default=None, max_length=500)


class NegotiationOfferOut(BaseModel):
    """Immutable negotiation offer snapshot."""

    id: UUID
    negotiation_id: UUID
    offered_by_user_id: UUID
    offer_number: int
    start_at: datetime
    end_at: datetime
    daily_rate_paise: int
    total_rental_paise: int
    security_deposit_paise: int
    pickup_mode: FulfillmentMode
    return_mode: FulfillmentMode
    pickup_delivery_fee_paise: int = 0
    return_delivery_fee_paise: int = 0
    terms_note: str | None = None
    status: OfferStatus
    expires_at: datetime
    created_at: datetime


class NegotiationMessageOut(BaseModel):
    """Negotiation thread message."""

    id: UUID
    negotiation_id: UUID
    sender_id: UUID
    offer_id: UUID | None = None
    message_text: str
    created_at: datetime


class NegotiationOut(BaseModel):
    """Full rental negotiation state, offer history, and messages."""

    id: UUID
    item_id: UUID
    item_title: str
    owner_id: UUID
    owner_name: str
    renter_id: UUID
    renter_name: str
    status: NegotiationStatus
    current_offer_id: UUID | None = None
    confirmed_rental_id: UUID | None = None
    expires_at: datetime
    accepted_at: datetime | None = None
    offers: list[NegotiationOfferOut]
    messages: list[NegotiationMessageOut]
    created_at: datetime
    updated_at: datetime


class RentalEventOut(BaseModel):
    """Auditable rental lifecycle event."""

    id: UUID
    rental_id: UUID
    actor_id: UUID | None = None
    event_type: RentalEventType
    from_status: RentalStatus | None = None
    to_status: RentalStatus | None = None
    metadata: dict[str, Any]
    created_at: datetime


class RentalPassSummaryOut(BaseModel):
    """Non-secret Rental Pass status metadata attached to Rental views."""

    is_active: bool
    expires_at: datetime
    revoked_at: datetime | None = None
    last_verified_at: datetime | None = None


class RentalPassTokenOut(BaseModel):
    """Participant-authorized Rental Pass credential."""

    rental_id: UUID
    rental_code: str
    rental_pass_token: str
    status: RentalStatus
    expires_at: datetime
    revoked_at: datetime | None = None


class RentalPassVerifyRequest(BaseModel):
    """Validate a presented Rental Pass token."""

    rental_pass_token: str = Field(min_length=16, max_length=256)


class RentalPassVerifyOut(BaseModel):
    """Result of Rental Pass verification."""

    valid: bool
    rental_id: UUID
    rental_code: str
    status: RentalStatus
    verified_at: datetime


class RentalPassRevokeRequest(BaseModel):
    """Revoke current Rental Pass with optional reason."""

    reason: str | None = Field(default=None, max_length=255)


class RentalOut(BaseModel):
    """Confirmed rental agreement with immutable snapshot and pass metadata."""

    id: UUID
    rental_code: str
    negotiation_id: UUID
    item_id: UUID
    owner_id: UUID
    owner_name: str
    renter_id: UUID
    renter_name: str
    item_title_snapshot: str
    item_category_snapshot: str
    currency: str
    start_at: datetime
    end_at: datetime
    agreed_daily_rate_paise: int
    agreed_total_rental_paise: int
    agreed_deposit_paise: int
    agreed_terms_note: str | None = None
    pickup_mode: FulfillmentMode
    return_mode: FulfillmentMode
    agreed_pickup_delivery_fee_paise: int = 0
    agreed_return_delivery_fee_paise: int = 0
    status: RentalStatus
    confirmed_at: datetime
    pickup_verified_at: datetime | None = None
    return_verified_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    rental_pass_summary: RentalPassSummaryOut | None = None
    events: list[RentalEventOut]


class ConfirmNegotiationResponse(BaseModel):
    """Confirmed rental + initial participant Rental Pass."""

    rental: RentalOut
    rental_pass_token: str


class RentalCancelRequest(BaseModel):
    """Cancel a confirmed rental prior to active fulfillment."""

    reason: str | None = Field(default=None, max_length=255)


class RentalOtpInitiateRequest(BaseModel):
    """Initiate pickup or return OTP with active Rental Pass verification."""

    rental_pass_token: str = Field(min_length=16, max_length=256)


class RentalOtpInitiateResponse(BaseModel):
    """OTP initiation status (dev_otp is only populated in controlled dev/test mode)."""

    rental: RentalOut
    purpose: RentalOtpPurpose
    expires_at: datetime
    dev_otp: str | None = None


class RentalOtpVerifyRequest(BaseModel):
    """Verify pickup or return OTP alongside the active Rental Pass."""

    otp: str = Field(min_length=4, max_length=12, pattern=r"^\d+$")
    rental_pass_token: str = Field(min_length=16, max_length=256)
