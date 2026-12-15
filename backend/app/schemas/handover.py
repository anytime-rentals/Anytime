from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import HandoverType, HandoverVerificationStatus
from app.schemas.delivery import DeliveryJobOut
from app.schemas.rental import RentalOut


class HandoverCodeGenerateRequest(BaseModel):
    """Designated Code Recipient generates a fresh 6-digit In-App Handover Code."""

    rental_id: UUID
    delivery_job_id: UUID | None = None
    handover_type: HandoverType
    rental_pass_token: str | None = Field(default=None, min_length=16, max_length=256)


class HandoverCodeVerifyRequest(BaseModel):
    """Designated Giver (Verifier) enters the 6-digit In-App Handover Code."""

    rental_id: UUID
    delivery_job_id: UUID | None = None
    handover_type: HandoverType
    handover_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    rental_pass_token: str | None = Field(default=None, min_length=16, max_length=256)


class HandoverVerificationOut(BaseModel):
    """Non-secret status metadata of a physical handover verification record."""

    id: UUID
    rental_id: UUID
    rental_code: str
    delivery_job_id: UUID | None = None
    job_code: str | None = None
    handover_type: HandoverType
    giver_user_id: UUID
    receiver_user_id: UUID
    status: HandoverVerificationStatus
    expires_at: datetime
    attempt_count: int
    max_attempts: int
    verified_at: datetime | None = None
    created_at: datetime
    viewer_role: Literal["GIVER", "RECEIVER", "PARTICIPANT", "ADMIN"]


class HandoverCodeGenerateOut(BaseModel):
    """Immediate In-App Handover Code payload returned ONLY to the designated receiver."""

    verification: HandoverVerificationOut
    handover_code: str
    expires_in_seconds: int
    rental: RentalOut | None = None
    delivery_job: DeliveryJobOut | None = None


class HandoverVerifyOut(BaseModel):
    """Result of verified physical handover with updated Rental and/or DeliveryJob state."""

    verification: HandoverVerificationOut
    rental: RentalOut | None = None
    delivery_job: DeliveryJobOut | None = None
