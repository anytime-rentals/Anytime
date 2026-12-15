/**
 * Single source of truth for ANYTIME domain contracts shared across
 * web (Owner/Renter), delivery (Partner), and admin applications.
 */

export type AccountCapability = "OWNER" | "RENTER";

export type UserRole = "OWNER" | "RENTER" | "DELIVERY_PARTNER" | "ADMIN";

export type PlatformRole = "USER" | "DELIVERY_PARTNER" | "ADMIN";

export type DeliveryApprovalStatus = "PENDING" | "APPROVED" | "SUSPENDED";

export type FulfillmentMode = "SELF" | "DELIVERY";

export type RentalStatus =
  | "CONFIRMED"
  | "PICKUP_PENDING"
  | "ACTIVE"
  | "RETURN_PENDING"
  | "RETURNED"
  | "COMPLETED"
  | "DISPUTED"
  | "CANCELLED";

export type NegotiationStatus =
  | "REQUESTED"
  | "NEGOTIATING"
  | "ACCEPTED"
  | "REJECTED"
  | "CANCELLED"
  | "EXPIRED";

export type OfferStatus =
  | "PENDING"
  | "SUPERSEDED"
  | "ACCEPTED"
  | "REJECTED"
  | "EXPIRED";

export type RentalOtpPurpose = "PICKUP" | "RETURN";

export type RentalEventType =
  | "RENTAL_CONFIRMED"
  | "PASS_ISSUED"
  | "PASS_VERIFIED"
  | "PASS_REVOKED"
  | "PASS_ROTATED"
  | "PICKUP_INITIATED"
  | "PICKUP_VERIFIED"
  | "RETURN_INITIATED"
  | "RETURN_VERIFIED"
  | "RENTAL_CANCELLED";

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

export type ItemMediaType = "IMAGE" | "VIDEO";

export type AvailabilityBlockReason = "OWNER_BLOCK" | "CONFIRMED_RENTAL";

export type MembershipRoleScope = "OWNER" | "RENTER";

export type MembershipPlanTier = "FREE" | "BASIC" | "PLUS" | "PRO";

export type SubscriptionStatus = "ACTIVE" | "CANCELLED" | "EXPIRED";

export interface UserProfile {
  full_name: string;
  display_name?: string | null;
  bio?: string | null;
  city?: string | null;
  neighborhood?: string | null;
  avatar_url?: string | null;
}

export interface DeliveryPartnerProfile {
  vehicle_type: string;
  service_area: string;
  license_number?: string | null;
  approval_status: DeliveryApprovalStatus;
}

export interface UserSummary {
  id: string;
  email: string;
  phone?: string | null;
  active_role: UserRole;
  roles: UserRole[];
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
  profile: UserProfile;
  delivery_partner_profile?: DeliveryPartnerProfile | null;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_at: string;
  session_id: string;
}

export interface AuthResponse {
  tokens: TokenPair;
  user: UserSummary;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  phone?: string;
  city?: string;
  account_type?: "STANDARD" | "DELIVERY_PARTNER";
  vehicle_type?: string;
  service_area?: string;
  license_number?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UpdateProfileRequest {
  full_name?: string;
  display_name?: string;
  bio?: string;
  city?: string;
  neighborhood?: string;
  phone?: string;
}

export interface UpdateDeliveryPartnerProfileRequest {
  vehicle_type?: string;
  service_area?: string;
  license_number?: string;
}

export interface SwitchRoleResponse {
  user: UserSummary;
  tokens: TokenPair;
}

export interface MembershipPlan {
  id: string;
  code: string;
  role_scope: MembershipRoleScope;
  tier: MembershipPlanTier;
  name: string;
  description?: string | null;
  currency: string;
  monthly_price_paise: number;
  billing_interval_days: number;
  entitlements: Record<string, unknown>;
  is_default: boolean;
  is_active: boolean;
}

export interface MembershipPlanUpdateRequest {
  name?: string;
  description?: string;
  monthly_price_paise?: number;
  is_active?: boolean;
}

export interface UserMembership {
  id: string;
  user_id: string;
  plan_id: string;
  role_scope: MembershipRoleScope;
  status: SubscriptionStatus;
  starts_at: string;
  ends_at?: string | null;
  cancelled_at?: string | null;
  plan: MembershipPlan;
}

export interface RoleEntitlement {
  role_scope: MembershipRoleScope;
  plan_code?: string | null;
  tier?: MembershipPlanTier | null;
  status?: SubscriptionStatus | null;
  entitlements: Record<string, unknown>;
}

export interface MyMembershipsResponse {
  subscriptions: UserMembership[];
  entitlements_by_scope: Record<MembershipRoleScope, RoleEntitlement>;
}

export interface AdminOverview {
  total_users: number;
  active_sessions: number;
  active_memberships: number;
  pending_delivery_partners: number;
  configured_plans: number;
}

export interface AdminUserSummary {
  id: string;
  email: string;
  full_name: string;
  active_role: UserRole;
  roles: UserRole[];
  is_active: boolean;
  is_verified: boolean;
  delivery_approval_status?: DeliveryApprovalStatus | null;
  created_at: string;
}

export interface ItemMedia {
  id: string;
  item_id: string;
  media_url: string;
  object_key?: string | null;
  media_type: ItemMediaType;
  sort_order: number;
}

export interface AvailabilityBlock {
  id: string;
  item_id: string;
  starts_at: string;
  ends_at: string;
  reason: AvailabilityBlockReason;
  notes?: string | null;
}

export interface ItemOwnerSummary {
  id: string;
  full_name: string;
  city?: string | null;
}

export interface ItemSummary {
  id: string;
  owner_id: string;
  owner: ItemOwnerSummary;
  title: string;
  description: string;
  category: string;
  condition_summary: string;
  currency: string;
  hourly_rate_paise?: number | null;
  daily_rate_paise: number;
  weekly_rate_paise?: number | null;
  security_deposit_paise: number;
  latitude: number;
  longitude: number;
  city: string;
  neighborhood?: string | null;
  allows_self_pickup: boolean;
  allows_delivery_pickup: boolean;
  allows_self_return: boolean;
  allows_delivery_return: boolean;
  is_active: boolean;
  distance_km?: number | null;
  media: ItemMedia[];
  availability_blocks: AvailabilityBlock[];
  created_at: string;
  updated_at: string;
}

export interface ItemCreateRequest {
  title: string;
  description: string;
  category: string;
  condition_summary: string;
  currency?: string;
  hourly_rate_paise?: number;
  daily_rate_paise: number;
  weekly_rate_paise?: number;
  security_deposit_paise?: number;
  latitude: number;
  longitude: number;
  city: string;
  neighborhood?: string;
  allows_self_pickup?: true;
  allows_delivery_pickup?: boolean;
  allows_self_return?: true;
  allows_delivery_return?: boolean;
  media?: Array<{
    media_url: string;
    object_key?: string;
    media_type?: ItemMediaType;
    sort_order?: number;
  }>;
}

export interface ItemUpdateRequest {
  title?: string;
  description?: string;
  category?: string;
  condition_summary?: string;
  daily_rate_paise?: number;
  weekly_rate_paise?: number;
  security_deposit_paise?: number;
  city?: string;
  neighborhood?: string;
  allows_delivery_pickup?: boolean;
  allows_delivery_return?: boolean;
  is_active?: boolean;
}

export interface ItemDiscoveryParams {
  q?: string;
  city?: string;
  category?: string;
  min_daily_rate_paise?: number;
  max_daily_rate_paise?: number;
  delivery_pickup_only?: boolean;
  delivery_return_only?: boolean;
  lat?: number;
  lng?: number;
  radius_km?: number;
  start_at?: string;
  end_at?: string;
  limit?: number;
  offset?: number;
}

export interface ItemDiscoveryResponse {
  items: ItemSummary[];
  total: number;
}

export interface AvailabilityBlockCreateRequest {
  starts_at: string;
  ends_at: string;
  notes?: string;
}

export interface RentalRequestCreate {
  item_id: string;
  start_at: string;
  end_at: string;
  proposed_daily_rate_paise?: number;
  proposed_deposit_paise?: number;
  pickup_mode: FulfillmentMode;
  return_mode: FulfillmentMode;
  terms_note?: string;
  initial_message?: string;
}

export interface CounterOfferCreate {
  start_at?: string;
  end_at?: string;
  daily_rate_paise: number;
  security_deposit_paise: number;
  pickup_mode: FulfillmentMode;
  return_mode: FulfillmentMode;
  terms_note?: string;
  message_text?: string;
}

export interface NegotiationOffer {
  id: string;
  negotiation_id: string;
  offered_by_user_id: string;
  offer_number: number;
  start_at: string;
  end_at: string;
  daily_rate_paise: number;
  total_rental_paise: number;
  security_deposit_paise: number;
  pickup_mode: FulfillmentMode;
  return_mode: FulfillmentMode;
  terms_note?: string | null;
  status: OfferStatus;
  expires_at: string;
  created_at: string;
}

export interface NegotiationMessage {
  id: string;
  negotiation_id: string;
  sender_id: string;
  offer_id?: string | null;
  message_text: string;
  created_at: string;
}

export interface NegotiationSummary {
  id: string;
  item_id: string;
  item_title: string;
  owner_id: string;
  owner_name: string;
  renter_id: string;
  renter_name: string;
  status: NegotiationStatus;
  current_offer_id?: string | null;
  confirmed_rental_id?: string | null;
  expires_at: string;
  accepted_at?: string | null;
  offers: NegotiationOffer[];
  messages: NegotiationMessage[];
  created_at: string;
  updated_at: string;
}

export interface RentalEvent {
  id: string;
  rental_id: string;
  actor_id?: string | null;
  event_type: RentalEventType;
  from_status?: RentalStatus | null;
  to_status?: RentalStatus | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface RentalPassStatusSummary {
  is_active: boolean;
  expires_at: string;
  revoked_at?: string | null;
  last_verified_at?: string | null;
}

export interface RentalPassTokenResponse {
  rental_id: string;
  rental_code: string;
  rental_pass_token: string;
  status: RentalStatus;
  expires_at: string;
  revoked_at?: string | null;
}

export interface RentalPassVerifyResponse {
  valid: boolean;
  rental_id: string;
  rental_code: string;
  status: RentalStatus;
  verified_at: string;
}

export interface RentalAgreement {
  id: string;
  rental_code: string;
  negotiation_id: string;
  item_id: string;
  owner_id: string;
  owner_name: string;
  renter_id: string;
  renter_name: string;
  item_title_snapshot: string;
  item_category_snapshot: string;
  currency: string;
  start_at: string;
  end_at: string;
  agreed_daily_rate_paise: number;
  agreed_total_rental_paise: number;
  agreed_deposit_paise: number;
  agreed_terms_note?: string | null;
  pickup_mode: FulfillmentMode;
  return_mode: FulfillmentMode;
  status: RentalStatus;
  confirmed_at: string;
  pickup_verified_at?: string | null;
  return_verified_at?: string | null;
  cancelled_at?: string | null;
  cancellation_reason?: string | null;
  rental_pass_summary?: RentalPassStatusSummary | null;
  events: RentalEvent[];
}

export interface ConfirmNegotiationResponse {
  rental: RentalAgreement;
  rental_pass_token: string;
}

export interface RentalOtpInitiateResponse {
  rental: RentalAgreement;
  purpose: RentalOtpPurpose;
  expires_at: string;
  dev_otp?: string | null;
}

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
