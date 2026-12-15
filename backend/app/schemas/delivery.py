from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import (
    DeliveryComplaintStatus,
    DeliveryEventType,
    DeliveryLegStatus,
    DeliveryLegType,
    DeliveryOtpPurpose,
    DeliveryPricingMode,
)


class DeliveryPricingConfigOut(BaseModel):
    """Database-configured delivery pricing rule."""

    id: UUID
    code: str
    name: str
    city: str | None = None
    currency: str
    pricing_mode: DeliveryPricingMode
    base_pickup_fee_paise: int
    base_return_fee_paise: int
    per_km_rate_paise: int
    min_fee_paise: int
    is_default: bool
    is_active: bool


class DeliveryPricingCreateRequest(BaseModel):
    """Admin creation payload for delivery pricing rule."""

    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=2, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    pricing_mode: DeliveryPricingMode = DeliveryPricingMode.DISTANCE
    base_pickup_fee_paise: int = Field(ge=0)
    base_return_fee_paise: int = Field(ge=0)
    per_km_rate_paise: int = Field(default=0, ge=0)
    min_fee_paise: int = Field(default=0, ge=0)
    is_default: bool = False
    is_active: bool = True


class DeliveryPricingUpdateRequest(BaseModel):
    """Admin update payload for delivery pricing rule."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    pricing_mode: DeliveryPricingMode | None = None
    base_pickup_fee_paise: int | None = Field(default=None, ge=0)
    base_return_fee_paise: int | None = Field(default=None, ge=0)
    per_km_rate_paise: int | None = Field(default=None, ge=0)
    min_fee_paise: int | None = Field(default=None, ge=0)
    is_default: bool | None = None
    is_active: bool | None = None


class DeliveryQuoteOut(BaseModel):
    """Transparent pre-confirmation delivery fee breakdown."""

    item_id: UUID
    pricing_rule_code: str
    currency: str
    pricing_mode: DeliveryPricingMode
    estimated_distance_km: float | None = None
    pickup_delivery_fee_paise: int
    return_delivery_fee_paise: int
    total_delivery_fee_paise: int


class DeliveryJobEventOut(BaseModel):
    """Audit event for a delivery job."""

    id: UUID
    job_id: UUID
    actor_id: UUID | None = None
    event_type: DeliveryEventType
    from_status: DeliveryLegStatus | None = None
    to_status: DeliveryLegStatus | None = None
    metadata: dict[str, Any]
    created_at: datetime


class AssignedPartnerPublicOut(BaseModel):
    """Privacy-preserving assigned partner info shown to rental participants."""

    partner_id: UUID
    display_name: str
    vehicle_type: str
    vehicle_details: str | None = None


class DeliveryJobOut(BaseModel):
    """Delivery job representation with strict privacy boundaries."""

    id: UUID
    job_code: str
    rental_id: UUID
    rental_code: str
    leg_type: DeliveryLegType
    status: DeliveryLegStatus
    assigned_partner_id: UUID | None = None
    offered_to_partner_id: UUID | None = None
    offer_expires_at: datetime | None = None
    assigned_partner: AssignedPartnerPublicOut | None = None
    city: str
    service_area: str
    origin_neighborhood: str | None = None
    destination_neighborhood: str | None = None
    # Exact addresses are only populated for the assigned active partner or Admin.
    origin_address: str | None = None
    destination_address: str | None = None
    estimated_distance_km: float | None = None
    currency: str
    delivery_fee_paise: int
    pricing_rule_code: str
    accepted_at: datetime | None = None
    collected_at: datetime | None = None
    in_transit_at: datetime | None = None
    completed_at: datetime | None = None
    failed_at: datetime | None = None
    cancelled_at: datetime | None = None
    failure_reason: str | None = None
    cancellation_reason: str | None = None
    events: list[DeliveryJobEventOut]
    created_at: datetime


class DeliveryPartnerSummaryOut(BaseModel):
    """Partner dashboard metrics derived from recorded delivery jobs."""

    available_jobs_count: int
    assigned_jobs_count: int
    active_jobs_count: int
    completed_jobs_count: int
    cancelled_or_failed_jobs_count: int
    recorded_completed_fees_paise: int
    currency: str = "INR"


class DeliveryJobActionReasonRequest(BaseModel):
    """Reason for rejecting or failing a delivery job."""

    reason: str = Field(min_length=3, max_length=255)


class DeliveryOtpInitiateOut(BaseModel):
    """Result of issuing a collection or delivery verification OTP."""

    job_id: UUID
    purpose: DeliveryOtpPurpose
    expires_at: datetime
    dev_otp: str | None = None


class DeliveryOtpVerifyRequest(BaseModel):
    """Partner submits collection or delivery verification OTP."""

    otp: str = Field(min_length=4, max_length=12, pattern=r"^\d+$")


class DeliveryJobAssignRequest(BaseModel):
    """Admin assigns/offers a job to an eligible partner."""

    partner_user_id: UUID
    offer_expiry_minutes: int = Field(default=15, ge=1, le=1440)


class DeliveryComplaintCreateRequest(BaseModel):
    """Owner or renter files a complaint on a delivery job."""

    reason_code: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=5, max_length=2000)


class DeliveryComplaintUpdateRequest(BaseModel):
    """Admin reviews or resolves a delivery complaint."""

    status: DeliveryComplaintStatus
    resolution_notes: str | None = Field(default=None, max_length=2000)


class DeliveryComplaintOut(BaseModel):
    """Serialized delivery complaint."""

    id: UUID
    job_id: UUID
    rental_id: UUID
    reported_by_user_id: UUID
    reason_code: str
    description: str
    status: DeliveryComplaintStatus
    resolution_notes: str | None = None
    resolved_by_admin_id: UUID | None = None
    created_at: datetime


class AdminDeliveryMetricsOut(BaseModel):
    """Admin delivery operations metrics."""

    pending_partners: int
    approved_partners: int
    rejected_partners: int
    suspended_partners: int
    total_jobs: int
    pending_assignment_jobs: int
    active_jobs: int
    completed_jobs: int
    failed_jobs: int
    open_complaints: int
    recorded_completed_fees_paise: int


class AdminAuditLogOut(BaseModel):
    """Admin audit trail record."""

    id: UUID
    actor_admin_id: UUID
    action: str
    entity_type: str
    entity_id: str
    metadata: dict[str, Any]
    created_at: datetime
