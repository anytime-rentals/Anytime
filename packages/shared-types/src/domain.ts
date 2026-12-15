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
