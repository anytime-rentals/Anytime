/**
 * Single source of truth for ANYTIME domain contracts shared across
 * web (Owner/Renter), delivery (Partner), and admin applications.
 *
 * Product invariants reflected in types:
 * - Rental-only marketplace (no sale or classified listing types)
 * - Single account supports both Owner and Renter capabilities
 * - Pickup and return fulfillment modes are configured independently
 * - Self-pickup and self-return are always available
 */

export type AccountCapability = "OWNER" | "RENTER";

export type PlatformRole = "USER" | "DELIVERY_PARTNER" | "ADMIN";

export type FulfillmentMode = "SELF" | "DELIVERY";

export type RentalStatus =
  | "NEGOTIATING"
  | "CONFIRMED"
  | "PICKUP_PENDING"
  | "HANDED_OVER"
  | "ACTIVE"
  | "RETURN_PENDING"
  | "RETURNED"
  | "COMPLETED"
  | "DISPUTED"
  | "CANCELLED";

export type DeliveryLegType = "PICKUP" | "RETURN";

export type DeliveryLegStatus =
  | "REQUESTED"
  | "ASSIGNED"
  | "EN_ROUTE"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type ConditionStage = "PRE_HANDOVER" | "POST_RETURN";

export type DisputeStatus = "OPEN" | "UNDER_REVIEW" | "RESOLVED" | "CLOSED";

export type MembershipPlanTier = "FREE" | "PLUS" | "PRO";

export interface RentalPassSummary {
  rentalId: string;
  passCode: string;
  status: RentalStatus;
  pickupMode: FulfillmentMode;
  returnMode: FulfillmentMode;
  startAt: string;
  endAt: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  version: string;
  database: "connected" | "unavailable" | "not_configured";
  timestamp: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface ApiResponse<T> {
  data: T;
  meta?: Record<string, unknown>;
}
