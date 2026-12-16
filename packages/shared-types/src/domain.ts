/**
 * Single source of truth for ANYTIME domain contracts shared across
 * web (Owner/Renter), delivery (Partner), and admin applications.
 */

export type AccountCapability = "OWNER" | "RENTER";

export type UserRole = "OWNER" | "RENTER" | "DELIVERY_PARTNER" | "ADMIN";

export type PlatformRole = "USER" | "DELIVERY_PARTNER" | "ADMIN";

export type DeliveryApprovalStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "SUSPENDED";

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

export type AuthOtpPurpose =
  | "REGISTRATION_VERIFICATION"
  | "LOGIN_VERIFICATION";

export type HandoverType =
  | "SELF_PICKUP"
  | "SELF_RETURN"
  | "DELIVERY_PICKUP_COLLECTION"
  | "DELIVERY_PICKUP_DROPOFF"
  | "DELIVERY_RETURN_COLLECTION"
  | "DELIVERY_RETURN_DROPOFF";

export type HandoverVerificationStatus =
  | "PENDING"
  | "VERIFIED"
  | "EXPIRED"
  | "LOCKED"
  | "SUPERSEDED"
  | "CANCELLED";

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
  | "HANDOVER_CODE_GENERATED"
  | "HANDOVER_VERIFICATION_FAILED"
  | "EVIDENCE_CHECKPOINT_SUBMITTED"
  | "EVIDENCE_CHECKPOINT_LOCKED"
  | "EVIDENCE_MISSING_EXCEPTION"
  | "EVIDENCE_PARTNER_INCIDENT_REPORTED"
  | "REVIEW_SUBMITTED"
  | "DISPUTE_OPENED"
  | "DISPUTE_UPDATED"
  | "DISPUTE_RESOLVED"
  | "RENTAL_CANCELLED";

export type DeliveryLegType = "PICKUP" | "RETURN";

export type DeliveryLegStatus =
  | "PENDING_ASSIGNMENT"
  | "OFFERED"
  | "ACCEPTED"
  | "PARTNER_TO_PICKUP"
  | "ITEM_COLLECTED"
  | "IN_TRANSIT"
  | "DELIVERED"
  | "RETURNED_TO_ORIGIN"
  | "CANCELLED"
  | "FAILED";

export type DeliveryPricingMode = "FIXED" | "DISTANCE";

export type DeliveryComplaintStatus =
  | "OPEN"
  | "UNDER_REVIEW"
  | "RESOLVED"
  | "DISMISSED";

export type ConditionStage = "PRE_HANDOVER" | "POST_RETURN";

export type EvidenceCheckpointStatus =
  | "OPEN"
  | "SUBMITTED"
  | "LOCKED"
  | "MISSING_EXCEPTION"
  | "CANCELLED";

export type EvidencePartyRole =
  | "OWNER"
  | "RENTER"
  | "DELIVERY_PARTNER"
  | "ADMIN";

export type EvidenceUploadStatus =
  | "PENDING_UPLOAD"
  | "UPLOADED"
  | "FAILED"
  | "DELETED"
  | "EXPIRED";

export type EvidenceMissingReason =
  | "OWNER_MISSING"
  | "RENTER_MISSING"
  | "BOTH_MISSING"
  | "PARTY_REFUSED"
  | "UPLOAD_FAILED"
  | "CANCELLED_BEFORE_HANDOVER";

export type ReviewModerationStatus =
  | "PUBLISHED"
  | "REPORTED"
  | "HIDDEN"
  | "REMOVED";

export type ReviewReportStatus =
  | "OPEN"
  | "REVIEWED"
  | "DISMISSED"
  | "ACTION_TAKEN";

export type DisputeCategory =
  | "ITEM_DAMAGED"
  | "CONDITION_MISMATCH"
  | "MISSING_ACCESSORIES"
  | "ITEM_NOT_RETURNED"
  | "LATE_RETURN"
  | "DELIVERY_DAMAGE"
  | "DELIVERY_FAILURE"
  | "INCOMPLETE_HANDOVER"
  | "OTHER";

export type DisputeStatus =
  | "OPEN"
  | "UNDER_REVIEW"
  | "WAITING_FOR_INFORMATION"
  | "RESOLVED"
  | "REJECTED"
  | "CLOSED";

export type DisputeEventType =
  | "DISPUTE_CREATED"
  | "MESSAGE_ADDED"
  | "EVIDENCE_ATTACHED"
  | "ADDITIONAL_INFO_REQUESTED"
  | "STATUS_CHANGED"
  | "ADMIN_ASSIGNED"
  | "DISPUTE_RESOLVED"
  | "DISPUTE_REJECTED"
  | "DISPUTE_CLOSED";

export type ItemMediaType = "IMAGE" | "VIDEO";

export type AvailabilityBlockReason = "OWNER_BLOCK" | "CONFIRMED_RENTAL";

export type MembershipRoleScope = "OWNER" | "RENTER";

export type MembershipPlanTier = "FREE" | "BASIC" | "PLUS" | "PRO";

export type SubscriptionStatus = "ACTIVE" | "CANCELLED" | "EXPIRED";

export type VerificationScope = "EMAIL" | "PHONE" | "IDENTITY" | "DELIVERY_PARTNER";

export type VerificationStatus =
  | "NOT_STARTED"
  | "PENDING"
  | "UNDER_REVIEW"
  | "APPROVED"
  | "REJECTED"
  | "RESUBMISSION_REQUIRED";

export type AdminPermissionScope =
  | "SUPER_ADMIN"
  | "TRUST_MODERATOR"
  | "OPERATIONS"
  | "SECURITY_AUDITOR";

export type ReviewSubjectRole = "OWNER" | "RENTER" | "DELIVERY_PARTNER";

export type DeliveryConversationStatus = "ACTIVE" | "READ_ONLY" | "CLOSED";

export type ChatMessageType = "TEXT" | "QUICK_REPLY" | "SYSTEM_NOTICE";

export type ChatReportStatus = "OPEN" | "REVIEWED" | "ACTION_TAKEN" | "DISMISSED";

export type NotificationCategory =
  | "RENTAL_REQUEST"
  | "NEGOTIATION"
  | "RENTAL_CONFIRMED"
  | "DELIVERY_ASSIGNMENT"
  | "CHAT_MESSAGE"
  | "DELIVERY_PROGRESS"
  | "HANDOVER_COMPLETE"
  | "REVIEW_REQUEST"
  | "VERIFICATION_STATUS"
  | "DISPUTE_ALERT"
  | "SECURITY_ALERT";

export type SecurityEventSeverity = "INFO" | "WARN" | "HIGH" | "CRITICAL";

export interface UserProfile {
  full_name: string;
  display_name?: string | null;
  bio?: string | null;
  city?: string | null;
  neighborhood?: string | null;
  avatar_url?: string | null;
  avatar_thumb_url?: string | null;
  preferred_latitude?: number | null;
  preferred_longitude?: number | null;
}

export interface DeliveryPartnerProfile {
  vehicle_type: string;
  vehicle_details?: string | null;
  service_area: string;
  license_number?: string | null;
  verification_doc_ref?: string | null;
  contact_phone?: string | null;
  is_available: boolean;
  approval_status: DeliveryApprovalStatus;
  rejection_reason?: string | null;
}

export interface UserSummary {
  id: string;
  email: string;
  phone?: string | null;
  active_role: UserRole;
  roles: UserRole[];
  admin_scope?: AdminPermissionScope | null;
  is_verified: boolean;
  email_verified?: boolean;
  phone_verified?: boolean;
  is_active: boolean;
  suspended_at?: string | null;
  deletion_requested_at?: string | null;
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
  vehicle_details?: string;
  service_area?: string;
  license_number?: string;
  verification_doc_ref?: string;
  contact_phone?: string;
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
  preferred_latitude?: number | null;
  preferred_longitude?: number | null;
}

export interface UpdateDeliveryPartnerProfileRequest {
  vehicle_type?: string;
  vehicle_details?: string;
  service_area?: string;
  license_number?: string;
  verification_doc_ref?: string;
  contact_phone?: string;
  is_available?: boolean;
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
  delivery_partner_profile?: DeliveryPartnerProfile | null;
  created_at: string;
}

export interface CategoryAttributeField {
  key: string;
  label: string;
  type: "text" | "number" | "select" | "boolean";
  required?: boolean;
  options?: string[];
  placeholder?: string | null;
  unit?: string | null;
}

export interface CategorySubNode {
  id: string;
  parent_id?: string | null;
  slug: string;
  name: string;
  description?: string | null;
  icon_name: string;
  image_url?: string | null;
  attribute_schema: CategoryAttributeField[];
  sort_order: number;
  is_active: boolean;
  item_count: number;
}

export interface CategoryNode extends CategorySubNode {
  subcategories: CategorySubNode[];
}

export interface CategoryCreateRequest {
  parent_id?: string | null;
  slug: string;
  name: string;
  description?: string;
  icon_name?: string;
  image_url?: string;
  attribute_schema?: Array<Record<string, unknown>>;
  sort_order?: number;
  is_active?: boolean;
}

export interface CategoryUpdateRequest {
  parent_id?: string | null;
  slug?: string;
  name?: string;
  description?: string;
  icon_name?: string;
  image_url?: string;
  attribute_schema?: Array<Record<string, unknown>>;
  sort_order?: number;
  is_active?: boolean;
}

export interface ItemMediaUploadResult {
  object_key: string;
  media_url: string;
  media_type: ItemMediaType;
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
  category_id?: string | null;
  subcategory_id?: string | null;
  subcategory_name?: string | null;
  attributes?: Record<string, unknown>;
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
  pickup_address?: string | null;
  is_approximate_location?: boolean;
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
  category?: string;
  category_id?: string | null;
  subcategory_id?: string | null;
  attributes?: Record<string, unknown>;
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
  pickup_address?: string;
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
  category_id?: string | null;
  subcategory_id?: string | null;
  attributes?: Record<string, unknown>;
  condition_summary?: string;
  daily_rate_paise?: number;
  weekly_rate_paise?: number;
  security_deposit_paise?: number;
  city?: string;
  neighborhood?: string;
  pickup_address?: string;
  allows_delivery_pickup?: boolean;
  allows_delivery_return?: boolean;
  is_active?: boolean;
}

export interface ItemDiscoveryParams {
  q?: string;
  city?: string;
  category?: string;
  category_id?: string;
  subcategory_id?: string;
  min_daily_rate_paise?: number;
  max_daily_rate_paise?: number;
  delivery_pickup_only?: boolean;
  delivery_return_only?: boolean;
  lat?: number;
  lng?: number;
  radius_km?: number;
  start_at?: string;
  end_at?: string;
  sort?: "newest" | "price_asc" | "price_desc" | "distance";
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
  delivery_address?: string;
  delivery_latitude?: number;
  delivery_longitude?: number;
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
  delivery_address?: string;
  delivery_latitude?: number;
  delivery_longitude?: number;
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
  pickup_delivery_fee_paise: number;
  return_delivery_fee_paise: number;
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
  agreed_pickup_delivery_fee_paise: number;
  agreed_return_delivery_fee_paise: number;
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

export interface AuthOtpAckResponse {
  message: string;
  purpose: AuthOtpPurpose;
  expires_at: string;
  dev_otp?: string | null;
}

export interface AuthOtpVerifyResponse {
  verified: boolean;
  purpose: AuthOtpPurpose;
  user: UserSummary;
  tokens?: TokenPair | null;
}

export interface HandoverVerificationSummary {
  id: string;
  rental_id: string;
  rental_code: string;
  delivery_job_id?: string | null;
  job_code?: string | null;
  handover_type: HandoverType;
  giver_user_id: string;
  receiver_user_id: string;
  status: HandoverVerificationStatus;
  expires_at: string;
  attempt_count: number;
  max_attempts: number;
  verified_at?: string | null;
  created_at: string;
  viewer_role: "GIVER" | "RECEIVER" | "PARTICIPANT" | "ADMIN";
}

export interface HandoverCodeGenerateResponse {
  verification: HandoverVerificationSummary;
  handover_code: string;
  expires_in_seconds: number;
  rental?: RentalAgreement | null;
  delivery_job?: DeliveryJob | null;
}

export interface HandoverVerifyResponse {
  verification: HandoverVerificationSummary;
  rental?: RentalAgreement | null;
  delivery_job?: DeliveryJob | null;
}

export interface DeliveryPricingConfig {
  id: string;
  code: string;
  name: string;
  city?: string | null;
  currency: string;
  pricing_mode: DeliveryPricingMode;
  base_pickup_fee_paise: number;
  base_return_fee_paise: number;
  per_km_rate_paise: number;
  min_fee_paise: number;
  is_default: boolean;
  is_active: boolean;
}

export interface DeliveryQuote {
  item_id: string;
  pricing_rule_code: string;
  currency: string;
  pricing_mode: DeliveryPricingMode;
  estimated_distance_km?: number | null;
  pickup_delivery_fee_paise: number;
  return_delivery_fee_paise: number;
  total_delivery_fee_paise: number;
}

export interface DeliveryJobEvent {
  id: string;
  job_id: string;
  actor_id?: string | null;
  event_type: string;
  from_status?: DeliveryLegStatus | null;
  to_status?: DeliveryLegStatus | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AssignedPartnerPublic {
  partner_id: string;
  display_name: string;
  vehicle_type: string;
  vehicle_details?: string | null;
}

export interface DeliveryJob {
  id: string;
  job_code: string;
  rental_id: string;
  rental_code: string;
  leg_type: DeliveryLegType;
  status: DeliveryLegStatus;
  assigned_partner_id?: string | null;
  offered_to_partner_id?: string | null;
  offer_expires_at?: string | null;
  assigned_partner?: AssignedPartnerPublic | null;
  city: string;
  service_area: string;
  origin_neighborhood?: string | null;
  destination_neighborhood?: string | null;
  origin_address?: string | null;
  destination_address?: string | null;
  origin_latitude?: number | null;
  origin_longitude?: number | null;
  destination_latitude?: number | null;
  destination_longitude?: number | null;
  estimated_distance_km?: number | null;
  tracking_active?: boolean;
  currency: string;
  delivery_fee_paise: number;
  pricing_rule_code: string;
  accepted_at?: string | null;
  collected_at?: string | null;
  in_transit_at?: string | null;
  completed_at?: string | null;
  failed_at?: string | null;
  cancelled_at?: string | null;
  failure_reason?: string | null;
  cancellation_reason?: string | null;
  events: DeliveryJobEvent[];
  created_at: string;
}

export interface DeliveryPartnerSummary {
  available_jobs_count: number;
  assigned_jobs_count: number;
  active_jobs_count: number;
  completed_jobs_count: number;
  cancelled_or_failed_jobs_count: number;
  recorded_completed_fees_paise: number;
  currency: string;
}

export interface DeliveryComplaint {
  id: string;
  job_id: string;
  rental_id: string;
  reported_by_user_id: string;
  reason_code: string;
  description: string;
  status: DeliveryComplaintStatus;
  resolution_notes?: string | null;
  resolved_by_admin_id?: string | null;
  created_at: string;
}

export interface AdminDeliveryMetrics {
  pending_partners: number;
  approved_partners: number;
  rejected_partners: number;
  suspended_partners: number;
  total_jobs: number;
  pending_assignment_jobs: number;
  active_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  open_complaints: number;
  recorded_completed_fees_paise: number;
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

export interface EvidenceRequirementConfig {
  id: string;
  code: string;
  name: string;
  min_photo_count: number;
  max_photo_count: number;
  max_video_count: number;
  max_file_size_bytes: number;
  allowed_mime_types: string[];
  upload_expiry_seconds: number;
  is_default: boolean;
  is_active: boolean;
}

export interface RentalEvidence {
  id: string;
  rental_id: string;
  checkpoint_id: string;
  delivery_job_id?: string | null;
  submitted_by_user_id: string;
  submitter_role: EvidencePartyRole;
  stage: ConditionStage;
  media_type: ItemMediaType;
  safe_filename: string;
  mime_type: string;
  file_size_bytes: number;
  upload_status: EvidenceUploadStatus;
  upload_expires_at: string;
  uploaded_at?: string | null;
  captured_at?: string | null;
  description?: string | null;
  condition_notes?: string | null;
  accessories_notes?: string | null;
  visible_defects_notes?: string | null;
  is_append_only: boolean;
  is_locked: boolean;
  created_at: string;
}

export interface RentalEvidenceCheckpoint {
  id: string;
  rental_id: string;
  stage: ConditionStage;
  status: EvidenceCheckpointStatus;
  config_code: string;
  min_photo_count: number;
  max_photo_count: number;
  max_video_count: number;
  owner_submitted_at?: string | null;
  renter_submitted_at?: string | null;
  owner_locked_at?: string | null;
  renter_locked_at?: string | null;
  locked_at?: string | null;
  exception_reason?: EvidenceMissingReason | null;
  exception_reported_by_user_id?: string | null;
  exception_notes?: string | null;
  owner_uploaded_photos: number;
  renter_uploaded_photos: number;
  evidence_items: RentalEvidence[];
}

export interface EvidencePresignResponse {
  evidence_id: string;
  object_key: string;
  upload_url: string;
  method: string;
  required_headers: Record<string, string>;
  expires_at: string;
  upload_status: EvidenceUploadStatus;
}

export interface EvidenceDownloadUrlResponse {
  evidence_id: string;
  download_url: string;
  expires_at: string;
}

export interface RentalReview {
  id: string;
  rental_id: string;
  rental_code: string;
  item_id?: string | null;
  delivery_job_id?: string | null;
  reviewer_id: string;
  reviewer_name: string;
  reviewee_id: string;
  reviewee_name: string;
  reviewer_role: "OWNER" | "RENTER" | "DELIVERY_PARTNER";
  reviewee_role: ReviewSubjectRole;
  overall_rating: number;
  condition_rating?: number | null;
  communication_rating?: number | null;
  punctuality_rating?: number | null;
  accuracy_rating?: number | null;
  item_care_rating?: number | null;
  timeliness_rating?: number | null;
  professionalism_rating?: number | null;
  item_handling_rating?: number | null;
  comment: string;
  moderation_status: ReviewModerationStatus;
  created_at: string;
}

export interface AuthSessionSummary {
  id: string;
  active_role: UserRole;
  user_agent?: string | null;
  masked_ip?: string | null;
  is_current: boolean;
  created_at: string;
  last_used_at?: string | null;
  expires_at: string;
  revoked_at?: string | null;
  revoked_reason?: string | null;
}

export interface RoleReputationStats {
  role: ReviewSubjectRole;
  completed_count: number;
  active_listings_count: number;
  cancelled_count: number;
  response_rate_pct?: number | null;
  average_rating?: number | null;
  review_count: number;
  category_averages: Record<string, number>;
}

export interface PublicReviewSummary {
  id: string;
  reviewer_name: string;
  reviewer_role: string;
  reviewee_role: ReviewSubjectRole;
  overall_rating: number;
  condition_rating?: number | null;
  communication_rating?: number | null;
  punctuality_rating?: number | null;
  accuracy_rating?: number | null;
  item_care_rating?: number | null;
  timeliness_rating?: number | null;
  professionalism_rating?: number | null;
  item_handling_rating?: number | null;
  comment: string;
  created_at: string;
}

export interface PublicProfile {
  user_id: string;
  display_name: string;
  bio?: string | null;
  city?: string | null;
  neighborhood?: string | null;
  avatar_url?: string | null;
  avatar_thumb_url?: string | null;
  member_since: string;
  is_email_verified: boolean;
  is_phone_verified: boolean;
  is_identity_verified: boolean;
  owner_stats: RoleReputationStats;
  renter_stats: RoleReputationStats;
  partner_stats?: RoleReputationStats | null;
  reviews: PublicReviewSummary[];
}

export interface ProfileDashboard {
  user_id: string;
  member_since: string;
  active_memberships_count: number;
  membership_labels: string[];
  owner_stats: RoleReputationStats;
  renter_stats: RoleReputationStats;
  partner_stats?: RoleReputationStats | null;
  verification_statuses: Record<string, VerificationStatus>;
  unread_notifications_count: number;
}

export interface AvatarUploadResult {
  avatar_url: string;
  avatar_thumb_url: string;
}

export interface UserPreferences {
  notify_rentals: boolean;
  notify_negotiations: boolean;
  notify_chat: boolean;
  notify_delivery: boolean;
  notify_reviews: boolean;
  notify_verifications: boolean;
  notify_disputes: boolean;
  show_read_receipts: boolean;
  quiet_mode_enabled: boolean;
}

export interface DataExportRecord {
  id: string;
  status: string;
  created_at: string;
  expires_at?: string | null;
  bundle: Record<string, unknown>;
}

export interface AccountDeletionResponse {
  deletion_requested_at: string;
  status: string;
  message: string;
}

export interface UserVerificationRecord {
  id: string;
  user_id: string;
  verification_scope: VerificationScope;
  status: VerificationStatus;
  document_type?: string | null;
  has_document: boolean;
  submitted_note?: string | null;
  rejection_reason?: string | null;
  reviewed_at?: string | null;
  retention_expires_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface VerificationPresignResponse {
  verification_id: string;
  upload_url: string;
  expires_at: string;
  required_headers: Record<string, string>;
}

export interface ContactVerifyAck {
  scope: "EMAIL" | "PHONE";
  expires_at: string;
  dev_code?: string | null;
  message: string;
}

export interface AdminVerificationDocumentUrl {
  verification_id: string;
  download_url: string;
  expires_at: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender_name: string;
  sender_role: string;
  message_type: ChatMessageType;
  body: string;
  is_quick_reply: boolean;
  delivered_at?: string | null;
  created_at: string;
}

export interface DeliveryConversation {
  id: string;
  delivery_job_id: string;
  job_code: string;
  rental_id: string;
  rental_code: string;
  leg_type: string;
  job_status: string;
  status: DeliveryConversationStatus;
  unread_count: number;
  is_blocked_by_me: boolean;
  is_read_only: boolean;
  retention_until?: string | null;
  online_participant_roles: string[];
  quick_replies: string[];
  messages: ChatMessage[];
}

export interface ChatReport {
  id: string;
  conversation_id: string;
  delivery_job_id: string;
  rental_code: string;
  message_id?: string | null;
  reported_by_user_id: string;
  reason: string;
  details?: string | null;
  block_chat: boolean;
  status: ChatReportStatus;
  reviewed_by_admin_id?: string | null;
  resolution_notes?: string | null;
  created_at: string;
}

export interface UserNotification {
  id: string;
  category: NotificationCategory;
  title: string;
  body: string;
  entity_type?: string | null;
  entity_id?: string | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationFeed {
  unread_count: number;
  items: UserNotification[];
}

export interface SecurityEventRecord {
  id: string;
  user_id?: string | null;
  event_type: string;
  severity: SecurityEventSeverity;
  masked_ip?: string | null;
  request_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AdminRetentionRunResult {
  expired_notifications_deleted: number;
  expired_chat_messages_redacted: number;
  expired_kyc_objects_purged: number;
  ran_at: string;
}

export interface AdminObservabilityMetrics {
  uptime_seconds: number;
  http: {
    requests_total: number;
    status_2xx_3xx: number;
    status_4xx: number;
    status_5xx: number;
    rate_limit_hits: number;
    p50_ms: number;
    p95_ms: number;
    p99_ms: number;
  };
  database: {
    health: string;
    pool: {
      status: string;
      size?: number;
      checked_out?: number;
      overflow?: number;
    };
  };
  redis: {
    status: string;
    latency_ms?: number | null;
  };
  websocket: {
    active_connections: number;
    messages_delivered_total: number;
    p50_delivery_ms: number;
    p95_delivery_ms: number;
  };
  security: {
    events_recorded_total: number;
  };
}

export interface ReviewReport {
  id: string;
  review_id: string;
  reported_by_user_id: string;
  reason: string;
  details?: string | null;
  status: ReviewReportStatus;
  reviewed_by_admin_id?: string | null;
  resolution_notes?: string | null;
  created_at: string;
}

export interface DisputeMessage {
  id: string;
  dispute_id: string;
  sender_id: string;
  sender_role: string;
  message_text: string;
  is_internal_admin_note: boolean;
  created_at: string;
}

export interface DisputeEvidenceLink {
  id: string;
  dispute_id: string;
  evidence_id: string;
  attached_by_user_id: string;
  notes?: string | null;
  evidence: RentalEvidence;
  created_at: string;
}

export interface DisputeEvent {
  id: string;
  dispute_id: string;
  actor_id?: string | null;
  event_type: DisputeEventType;
  from_status?: DisputeStatus | null;
  to_status?: DisputeStatus | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface Dispute {
  id: string;
  dispute_code: string;
  rental_id: string;
  rental_code: string;
  delivery_job_id?: string | null;
  opened_by_user_id: string;
  against_user_id: string;
  category: DisputeCategory;
  title: string;
  description: string;
  status: DisputeStatus;
  assigned_admin_id?: string | null;
  additional_info_requested_from?: string | null;
  additional_info_prompt?: string | null;
  resolution_summary?: string | null;
  resolved_at?: string | null;
  closed_at?: string | null;
  messages: DisputeMessage[];
  evidence_links: DisputeEvidenceLink[];
  events: DisputeEvent[];
  created_at: string;
  updated_at: string;
}

export interface AdminDispute extends Dispute {
  internal_admin_notes?: string | null;
  resolved_by_admin_id?: string | null;
}

export interface AdminAuditLog {
  id: string;
  actor_admin_id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface MapRuntimeConfig {
  map_tile_url: string;
  map_attribution: string;
  geocoding_provider: string;
  geocoding_enabled: boolean;
  routing_provider: string;
  tracking_stale_after_seconds: number;
  tracking_min_interval_seconds: number;
  tracking_min_distance_meters: number;
}

export interface GeocodeResult {
  display_name: string;
  latitude: number;
  longitude: number;
  city?: string | null;
  neighborhood?: string | null;
  provider: string;
}

export interface GeocodeResponse {
  query: string;
  cached: boolean;
  attribution: string;
  results: GeocodeResult[];
}

export interface RoutePoint {
  latitude: number;
  longitude: number;
  label?: string | null;
}

export interface RouteEstimate {
  provider: string;
  is_approximate: boolean;
  eta_available: boolean;
  distance_km: number;
  distance_label: string;
  geometry: Array<[number, number]>;
}

export interface PartnerLocationUpdateRequest {
  latitude: number;
  longitude: number;
  accuracy_meters?: number | null;
  recorded_at: string;
}

export interface PartnerLocation {
  latitude: number;
  longitude: number;
  accuracy_meters?: number | null;
  recorded_at: string;
  received_at: string;
}

export interface DeliveryTrackingState {
  job_id: string;
  job_code: string;
  rental_id: string;
  rental_code: string;
  leg_type: DeliveryLegType;
  status: DeliveryLegStatus;
  tracking_active: boolean;
  tracking_allowed: boolean;
  is_stale: boolean;
  stale_after_seconds: number;
  throttled: boolean;
  stopped_at?: string | null;
  origin?: RoutePoint | null;
  destination?: RoutePoint | null;
  partner_location?: PartnerLocation | null;
  route_estimate?: RouteEstimate | null;
  viewer_role: "PARTICIPANT" | "PARTNER" | "ADMIN";
  map_attribution: string;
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
