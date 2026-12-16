import type {
  AccountDeletionResponse,
  AdminAuditLog,
  AdminDeliveryMetrics,
  AdminDispute,
  AdminObservabilityMetrics,
  AdminOverview,
  AdminPermissionScope,
  AdminRetentionRunResult,
  AdminUserSummary,
  AdminVerificationDocumentUrl,
  ApiErrorPayload,
  AuthOtpAckResponse,
  AuthOtpPurpose,
  AuthOtpVerifyResponse,
  AuthResponse,
  AuthSessionSummary,
  AvailabilityBlock,
  AvailabilityBlockCreateRequest,
  AvatarUploadResult,
  CategoryCreateRequest,
  CategoryNode,
  CategoryUpdateRequest,
  ChatMessage,
  ChatMessageType,
  ChatReport,
  ChatReportStatus,
  ConditionStage,
  ConfirmNegotiationResponse,
  ContactVerifyAck,
  CounterOfferCreate,
  DataExportRecord,
  DeliveryApprovalStatus,
  DeliveryComplaint,
  DeliveryComplaintStatus,
  DeliveryConversation,
  DeliveryJob,
  DeliveryPartnerProfile,
  DeliveryPartnerSummary,
  DeliveryPricingConfig,
  DeliveryPricingMode,
  DeliveryQuote,
  DeliveryTrackingState,
  Dispute,
  DisputeCategory,
  DisputeStatus,
  EvidenceDownloadUrlResponse,
  EvidenceMissingReason,
  EvidencePresignResponse,
  EvidenceRequirementConfig,
  FulfillmentMode,
  GeocodeResponse,
  HandoverCodeGenerateResponse,
  HandoverType,
  HandoverVerificationSummary,
  HandoverVerifyResponse,
  HealthResponse,
  ItemCreateRequest,
  ItemDiscoveryParams,
  ItemDiscoveryResponse,
  ItemMedia,
  ItemMediaType,
  ItemMediaUploadResult,
  ItemSummary,
  ItemUpdateRequest,
  LoginRequest,
  MapRuntimeConfig,
  MembershipPlan,
  MembershipPlanUpdateRequest,
  MembershipRoleScope,
  MyMembershipsResponse,
  NegotiationMessage,
  NegotiationSummary,
  NotificationFeed,
  PartnerLocationUpdateRequest,
  ProfileDashboard,
  PublicProfile,
  RegisterRequest,
  RentalAgreement,
  RentalEvidence,
  RentalEvidenceCheckpoint,
  RentalPassTokenResponse,
  RentalPassVerifyResponse,
  RentalRequestCreate,
  RentalReview,
  RentalStatus,
  ReviewModerationStatus,
  ReviewReport,
  ReviewSubjectRole,
  RouteEstimate,
  SecurityEventRecord,
  SecurityEventSeverity,
  SwitchRoleResponse,
  UpdateDeliveryPartnerProfileRequest,
  UpdateProfileRequest,
  UserMembership,
  UserNotification,
  UserPreferences,
  UserRole,
  UserSummary,
  UserVerificationRecord,
  VerificationPresignResponse,
  VerificationScope,
  VerificationStatus,
} from "@anytime/shared-types";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown>;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = payload.code;
    this.details = payload.details;
  }
}

export interface StoredTokens {
  accessToken: string;
  refreshToken: string;
}

export interface ApiClientConfig {
  baseUrl: string;
  getAuthToken?: () => string | null | undefined;
  getRefreshToken?: () => string | null | undefined;
  onTokensRefreshed?: (tokens: StoredTokens) => void;
}

export function createBrowserTokenStorage(storageKey = "anytime_auth_tokens") {
  return {
    load(): StoredTokens | null {
      if (typeof window === "undefined") return null;
      try {
        const raw = window.localStorage.getItem(storageKey);
        if (!raw) return null;
        const parsed = JSON.parse(raw) as Partial<StoredTokens>;
        if (!parsed.accessToken || !parsed.refreshToken) return null;
        return {
          accessToken: parsed.accessToken,
          refreshToken: parsed.refreshToken,
        };
      } catch {
        return null;
      }
    },
    save(tokens: StoredTokens): void {
      if (typeof window === "undefined") return;
      window.localStorage.setItem(storageKey, JSON.stringify(tokens));
    },
    clear(): void {
      if (typeof window === "undefined") return;
      window.localStorage.removeItem(storageKey);
    },
  };
}

export class AnytimeApiClient {
  private readonly baseUrl: string;
  private readonly getAuthToken?: () => string | null | undefined;
  private readonly getRefreshToken?: () => string | null | undefined;
  private readonly onTokensRefreshed?: (tokens: StoredTokens) => void;
  private refreshPromise: Promise<StoredTokens | null> | null = null;

  constructor(config: ApiClientConfig) {
    this.baseUrl = config.baseUrl.replace(/\/+$/, "");
    this.getAuthToken = config.getAuthToken;
    this.getRefreshToken = config.getRefreshToken;
    this.onTokensRefreshed = config.onTokensRefreshed;
  }

  private async tryRefreshSession(): Promise<StoredTokens | null> {
    if (this.refreshPromise) {
      return this.refreshPromise;
    }
    const refreshToken = this.getRefreshToken?.();
    if (!refreshToken) return null;
    this.refreshPromise = (async () => {
      try {
        const res = await fetch(`${this.baseUrl}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) return null;
        const body = (await res.json()) as AuthResponse;
        const next: StoredTokens = {
          accessToken: body.tokens.access_token,
          refreshToken: body.tokens.refresh_token,
        };
        this.onTokensRefreshed?.(next);
        return next;
      } catch {
        return null;
      } finally {
        this.refreshPromise = null;
      }
    })();
    return this.refreshPromise;
  }

  async request<T>(
    path: string,
    init: RequestInit = {},
    allowRefreshRetry = true,
  ): Promise<T> {
    const headers = new Headers(init.headers);
    const isBinary =
      typeof Blob !== "undefined" &&
      (init.body instanceof Blob || init.body instanceof ArrayBuffer);
    if (!headers.has("Content-Type") && init.body && !isBinary) {
      headers.set("Content-Type", "application/json");
    }

    const token = this.getAuthToken?.();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    let response = await fetch(`${this.baseUrl}${normalizedPath}`, {
      ...init,
      headers,
    });

    if (
      response.status === 401 &&
      allowRefreshRetry &&
      !normalizedPath.startsWith("/auth/login") &&
      !normalizedPath.startsWith("/auth/register") &&
      !normalizedPath.startsWith("/auth/refresh")
    ) {
      const refreshed = await this.tryRefreshSession();
      if (refreshed) {
        const retryHeaders = new Headers(init.headers);
        if (!retryHeaders.has("Content-Type") && init.body && !isBinary) {
          retryHeaders.set("Content-Type", "application/json");
        }
        retryHeaders.set("Authorization", `Bearer ${refreshed.accessToken}`);
        response = await fetch(`${this.baseUrl}${normalizedPath}`, {
          ...init,
          headers: retryHeaders,
        });
      }
    }

    if (!response.ok) {
      let payload: ApiErrorPayload = {
        code: "HTTP_ERROR",
        message: `Request failed with status ${response.status}`,
      };
      try {
        const body = (await response.json()) as Partial<ApiErrorPayload> & {
          detail?: string;
        };
        payload = {
          code: body.code ?? "HTTP_ERROR",
          message: body.message ?? body.detail ?? payload.message,
          details: body.details,
        };
      } catch {
        // Keep fallback payload when response body is not JSON.
      }
      throw new ApiClientError(response.status, payload);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  }

  getHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health", { method: "GET" });
  }

  register(payload: RegisterRequest): Promise<AuthResponse> {
    return this.request<AuthResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  login(payload: LoginRequest): Promise<AuthResponse> {
    return this.request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  refresh(refreshToken: string): Promise<AuthResponse> {
    return this.request<AuthResponse>("/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  }

  logout(allSessions = false): Promise<void> {
    return this.request<void>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ all_sessions: allSessions }),
    });
  }

  requestPasswordReset(email: string): Promise<{ message: string }> {
    return this.request<{ message: string }>("/auth/password-reset/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  }

  confirmPasswordReset(
    token: string,
    newPassword: string,
  ): Promise<{ message: string }> {
    return this.request<{ message: string }>("/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    });
  }

  getMe(): Promise<UserSummary> {
    return this.request<UserSummary>("/users/me", { method: "GET" });
  }

  updateMe(payload: UpdateProfileRequest): Promise<UserSummary> {
    return this.request<UserSummary>("/users/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  switchRole(targetRole: UserRole): Promise<SwitchRoleResponse> {
    return this.request<SwitchRoleResponse>("/users/me/switch-role", {
      method: "POST",
      body: JSON.stringify({ target_role: targetRole }),
    });
  }

  updateDeliveryProfile(
    payload: UpdateDeliveryPartnerProfileRequest,
  ): Promise<DeliveryPartnerProfile> {
    return this.request<DeliveryPartnerProfile>("/users/me/delivery-profile", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  getMembershipPlans(
    roleScope?: MembershipRoleScope,
  ): Promise<MembershipPlan[]> {
    const query = roleScope ? `?role_scope=${roleScope}` : "";
    return this.request<MembershipPlan[]>(`/memberships/plans${query}`, {
      method: "GET",
    });
  }

  getMyMemberships(): Promise<MyMembershipsResponse> {
    return this.request<MyMembershipsResponse>("/memberships/me", {
      method: "GET",
    });
  }

  subscribePlan(planId: string): Promise<UserMembership> {
    return this.request<UserMembership>("/memberships/subscribe", {
      method: "POST",
      body: JSON.stringify({ plan_id: planId }),
    });
  }

  cancelMembership(membershipId: string): Promise<UserMembership> {
    return this.request<UserMembership>(`/memberships/${membershipId}/cancel`, {
      method: "POST",
    });
  }

  getAdminOverview(): Promise<AdminOverview> {
    return this.request<AdminOverview>("/admin/overview", { method: "GET" });
  }

  getAdminUsers(): Promise<AdminUserSummary[]> {
    return this.request<AdminUserSummary[]>("/admin/users", { method: "GET" });
  }

  getAdminPlans(): Promise<MembershipPlan[]> {
    return this.request<MembershipPlan[]>("/admin/membership-plans", {
      method: "GET",
    });
  }

  updateAdminPlan(
    planId: string,
    payload: MembershipPlanUpdateRequest,
  ): Promise<MembershipPlan> {
    return this.request<MembershipPlan>(`/admin/membership-plans/${planId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  updatePartnerApproval(
    userId: string,
    approvalStatus: DeliveryApprovalStatus,
    rejectionReason?: string,
  ): Promise<DeliveryPartnerProfile> {
    return this.request<DeliveryPartnerProfile>(
      `/admin/delivery-partners/${userId}/status`,
      {
        method: "PATCH",
        body: JSON.stringify({
          approval_status: approvalStatus,
          rejection_reason: rejectionReason,
        }),
      },
    );
  }

  getAdminDeliveryMetrics(): Promise<AdminDeliveryMetrics> {
    return this.request<AdminDeliveryMetrics>("/admin/delivery/metrics", {
      method: "GET",
    });
  }

  getAdminDeliveryJobs(): Promise<DeliveryJob[]> {
    return this.request<DeliveryJob[]>("/admin/delivery/jobs", {
      method: "GET",
    });
  }

  assignAdminDeliveryJob(
    jobId: string,
    partnerUserId: string,
    offerExpiryMinutes = 15,
  ): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(`/admin/delivery/jobs/${jobId}/assign`, {
      method: "POST",
      body: JSON.stringify({
        partner_user_id: partnerUserId,
        offer_expiry_minutes: offerExpiryMinutes,
      }),
    });
  }

  reassignAdminDeliveryJob(jobId: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(
      `/admin/delivery/jobs/${jobId}/reassign`,
      { method: "POST" },
    );
  }

  getAdminDeliveryPricing(): Promise<DeliveryPricingConfig[]> {
    return this.request<DeliveryPricingConfig[]>("/admin/delivery/pricing", {
      method: "GET",
    });
  }

  updateAdminDeliveryPricing(
    configId: string,
    payload: {
      pricing_mode?: DeliveryPricingMode;
      base_pickup_fee_paise?: number;
      base_return_fee_paise?: number;
      per_km_rate_paise?: number;
      is_active?: boolean;
    },
  ): Promise<DeliveryPricingConfig> {
    return this.request<DeliveryPricingConfig>(
      `/admin/delivery/pricing/${configId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
    );
  }

  getAdminDeliveryComplaints(): Promise<DeliveryComplaint[]> {
    return this.request<DeliveryComplaint[]>("/admin/delivery/complaints", {
      method: "GET",
    });
  }

  updateAdminDeliveryComplaint(
    complaintId: string,
    status: DeliveryComplaintStatus,
    resolutionNotes?: string,
  ): Promise<DeliveryComplaint> {
    return this.request<DeliveryComplaint>(
      `/admin/delivery/complaints/${complaintId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ status, resolution_notes: resolutionNotes }),
      },
    );
  }

  getDeliveryQuote(params: {
    itemId: string;
    pickupMode: FulfillmentMode;
    returnMode: FulfillmentMode;
    deliveryLat?: number;
    deliveryLng?: number;
  }): Promise<DeliveryQuote> {
    const query = new URLSearchParams({
      item_id: params.itemId,
      pickup_mode: params.pickupMode,
      return_mode: params.returnMode,
    });
    if (params.deliveryLat !== undefined && params.deliveryLng !== undefined) {
      query.set("delivery_lat", String(params.deliveryLat));
      query.set("delivery_lng", String(params.deliveryLng));
    }
    return this.request<DeliveryQuote>(
      `/delivery/quote?${query.toString()}`,
      { method: "GET" },
    );
  }

  getAvailableDeliveryJobs(): Promise<DeliveryJob[]> {
    return this.request<DeliveryJob[]>("/delivery/jobs/available", {
      method: "GET",
    });
  }

  getMyDeliveryJobs(): Promise<DeliveryJob[]> {
    return this.request<DeliveryJob[]>("/delivery/jobs/mine", {
      method: "GET",
    });
  }

  getDeliverySummary(): Promise<DeliveryPartnerSummary> {
    return this.request<DeliveryPartnerSummary>("/delivery/summary", {
      method: "GET",
    });
  }

  getRentalDeliveryJobs(rentalId: string): Promise<DeliveryJob[]> {
    return this.request<DeliveryJob[]>(`/delivery/rentals/${rentalId}/jobs`, {
      method: "GET",
    });
  }

  acceptDeliveryJob(jobId: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(`/delivery/jobs/${jobId}/accept`, {
      method: "POST",
    });
  }

  rejectDeliveryJob(jobId: string, reason: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(`/delivery/jobs/${jobId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  enRouteDeliveryPickup(jobId: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(
      `/delivery/jobs/${jobId}/en-route-pickup`,
      { method: "POST" },
    );
  }

  markDeliveryInTransit(jobId: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(`/delivery/jobs/${jobId}/in-transit`, {
      method: "POST",
    });
  }

  failDeliveryJob(jobId: string, reason: string): Promise<DeliveryJob> {
    return this.request<DeliveryJob>(`/delivery/jobs/${jobId}/fail`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  createDeliveryComplaint(
    jobId: string,
    reasonCode: string,
    description: string,
  ): Promise<DeliveryComplaint> {
    return this.request<DeliveryComplaint>(
      `/delivery/jobs/${jobId}/complaints`,
      {
        method: "POST",
        body: JSON.stringify({ reason_code: reasonCode, description }),
      },
    );
  }

  resolveMediaUrl(mediaUrl: string): string {
    if (!mediaUrl) return mediaUrl;
    if (/^https?:\/\//i.test(mediaUrl) || mediaUrl.startsWith("data:")) {
      return mediaUrl;
    }
    const apiOrigin = this.baseUrl.replace(/\/api\/v1$/, "");
    if (mediaUrl.startsWith("/api/v1")) {
      return `${apiOrigin}${mediaUrl}`;
    }
    if (mediaUrl.startsWith("/")) {
      return `${this.baseUrl}${mediaUrl}`;
    }
    return mediaUrl;
  }

  getCategories(): Promise<CategoryNode[]> {
    return this.request<CategoryNode[]>("/categories", { method: "GET" });
  }

  getCategory(categoryId: string): Promise<CategoryNode> {
    return this.request<CategoryNode>(`/categories/${categoryId}`, {
      method: "GET",
    });
  }

  async uploadListingPhoto(file: File): Promise<ItemMediaUploadResult> {
    const token = this.getAuthToken?.();
    const headers: Record<string, string> = {
      "Content-Type": file.type || "image/jpeg",
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    const response = await fetch(`${this.baseUrl}/items/media/upload`, {
      method: "POST",
      headers,
      body: file,
    });
    if (!response.ok) {
      let msg = `Image upload failed (${response.status})`;
      try {
        const err = (await response.json()) as { message?: string };
        if (err.message) msg = err.message;
      } catch {
        // Keep fallback error text.
      }
      throw new ApiClientError(response.status, {
        code: "UPLOAD_ERROR",
        message: msg,
      });
    }
    return (await response.json()) as ItemMediaUploadResult;
  }

  discoverItems(
    params: ItemDiscoveryParams = {},
  ): Promise<ItemDiscoveryResponse> {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        query.set(key, String(value));
      }
    });
    const qs = query.toString();
    return this.request<ItemDiscoveryResponse>(
      `/items${qs ? `?${qs}` : ""}`,
      { method: "GET" },
    );
  }

  getMyItems(): Promise<ItemSummary[]> {
    return this.request<ItemSummary[]>("/items/mine", { method: "GET" });
  }

  getItem(itemId: string): Promise<ItemSummary> {
    return this.request<ItemSummary>(`/items/${itemId}`, { method: "GET" });
  }

  createItem(payload: ItemCreateRequest): Promise<ItemSummary> {
    return this.request<ItemSummary>("/items", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  updateItem(itemId: string, payload: ItemUpdateRequest): Promise<ItemSummary> {
    return this.request<ItemSummary>(`/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  addItemMedia(
    itemId: string,
    payload: {
      media_url: string;
      object_key?: string;
      media_type?: ItemMediaType;
      sort_order?: number;
    },
  ): Promise<ItemMedia> {
    return this.request<ItemMedia>(`/items/${itemId}/media`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  deleteItemMedia(itemId: string, mediaId: string): Promise<void> {
    return this.request<void>(`/items/${itemId}/media/${mediaId}`, {
      method: "DELETE",
    });
  }

  addAvailabilityBlock(
    itemId: string,
    payload: AvailabilityBlockCreateRequest,
  ): Promise<AvailabilityBlock> {
    return this.request<AvailabilityBlock>(
      `/items/${itemId}/availability-blocks`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  deleteAvailabilityBlock(itemId: string, blockId: string): Promise<void> {
    return this.request<void>(
      `/items/${itemId}/availability-blocks/${blockId}`,
      { method: "DELETE" },
    );
  }

  createRentalRequest(
    payload: RentalRequestCreate,
  ): Promise<NegotiationSummary> {
    return this.request<NegotiationSummary>("/negotiations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  listNegotiations(
    direction: "all" | "incoming" | "outgoing" = "all",
  ): Promise<NegotiationSummary[]> {
    return this.request<NegotiationSummary[]>(
      `/negotiations?direction=${direction}`,
      { method: "GET" },
    );
  }

  getNegotiation(negotiationId: string): Promise<NegotiationSummary> {
    return this.request<NegotiationSummary>(`/negotiations/${negotiationId}`, {
      method: "GET",
    });
  }

  sendNegotiationMessage(
    negotiationId: string,
    messageText: string,
  ): Promise<NegotiationMessage> {
    return this.request<NegotiationMessage>(
      `/negotiations/${negotiationId}/messages`,
      {
        method: "POST",
        body: JSON.stringify({ message_text: messageText }),
      },
    );
  }

  counterOffer(
    negotiationId: string,
    payload: CounterOfferCreate,
  ): Promise<NegotiationSummary> {
    return this.request<NegotiationSummary>(
      `/negotiations/${negotiationId}/counter-offer`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  rejectNegotiation(
    negotiationId: string,
    reason?: string,
  ): Promise<NegotiationSummary> {
    return this.request<NegotiationSummary>(
      `/negotiations/${negotiationId}/reject`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      },
    );
  }

  cancelNegotiation(negotiationId: string): Promise<NegotiationSummary> {
    return this.request<NegotiationSummary>(
      `/negotiations/${negotiationId}/cancel`,
      { method: "POST" },
    );
  }

  acceptNegotiation(
    negotiationId: string,
  ): Promise<ConfirmNegotiationResponse> {
    return this.request<ConfirmNegotiationResponse>(
      `/negotiations/${negotiationId}/accept`,
      { method: "POST" },
    );
  }

  listRentals(
    role: "all" | "owner" | "renter" = "all",
    status?: RentalStatus,
  ): Promise<RentalAgreement[]> {
    const query = new URLSearchParams({ role });
    if (status) query.set("status", status);
    return this.request<RentalAgreement[]>(`/rentals?${query.toString()}`, {
      method: "GET",
    });
  }

  getRental(rentalId: string): Promise<RentalAgreement> {
    return this.request<RentalAgreement>(`/rentals/${rentalId}`, {
      method: "GET",
    });
  }

  getRentalPass(rentalId: string): Promise<RentalPassTokenResponse> {
    return this.request<RentalPassTokenResponse>(`/rentals/${rentalId}/pass`, {
      method: "GET",
    });
  }

  verifyRentalPass(
    rentalId: string,
    rentalPassToken: string,
  ): Promise<RentalPassVerifyResponse> {
    return this.request<RentalPassVerifyResponse>(
      `/rentals/${rentalId}/pass/verify`,
      {
        method: "POST",
        body: JSON.stringify({ rental_pass_token: rentalPassToken }),
      },
    );
  }

  revokeRentalPass(
    rentalId: string,
    reason?: string,
  ): Promise<RentalAgreement> {
    return this.request<RentalAgreement>(`/rentals/${rentalId}/pass/revoke`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  rotateRentalPass(rentalId: string): Promise<RentalPassTokenResponse> {
    return this.request<RentalPassTokenResponse>(
      `/rentals/${rentalId}/pass/rotate`,
      { method: "POST" },
    );
  }

  cancelRental(rentalId: string, reason?: string): Promise<RentalAgreement> {
    return this.request<RentalAgreement>(`/rentals/${rentalId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  requestAuthOtp(
    email: string,
    purpose: AuthOtpPurpose,
  ): Promise<AuthOtpAckResponse> {
    return this.request<AuthOtpAckResponse>("/auth/otp/request", {
      method: "POST",
      body: JSON.stringify({ email, purpose }),
    });
  }

  verifyAuthOtp(
    email: string,
    purpose: AuthOtpPurpose,
    otp: string,
  ): Promise<AuthOtpVerifyResponse> {
    return this.request<AuthOtpVerifyResponse>("/auth/otp/verify", {
      method: "POST",
      body: JSON.stringify({ email, purpose, otp }),
    });
  }

  generateHandoverCode(payload: {
    rental_id: string;
    delivery_job_id?: string;
    handover_type: HandoverType;
    rental_pass_token?: string;
  }): Promise<HandoverCodeGenerateResponse> {
    return this.request<HandoverCodeGenerateResponse>("/handovers/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  verifyHandoverCode(payload: {
    rental_id: string;
    delivery_job_id?: string;
    handover_type: HandoverType;
    handover_code: string;
    rental_pass_token?: string;
  }): Promise<HandoverVerifyResponse> {
    return this.request<HandoverVerifyResponse>("/handovers/verify", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getRentalHandovers(rentalId: string): Promise<HandoverVerificationSummary[]> {
    return this.request<HandoverVerificationSummary[]>(
      `/handovers/rentals/${rentalId}`,
      { method: "GET" },
    );
  }

  getJobHandovers(jobId: string): Promise<HandoverVerificationSummary[]> {
    return this.request<HandoverVerificationSummary[]>(
      `/handovers/jobs/${jobId}`,
      { method: "GET" },
    );
  }

  getRentalEvidenceCheckpoints(
    rentalId: string,
  ): Promise<RentalEvidenceCheckpoint[]> {
    return this.request<RentalEvidenceCheckpoint[]>(
      `/evidence/rentals/${rentalId}/checkpoints`,
      { method: "GET" },
    );
  }

  presignRentalEvidence(
    rentalId: string,
    payload: {
      stage: ConditionStage;
      media_type: ItemMediaType;
      filename: string;
      mime_type: string;
      file_size_bytes: number;
      captured_at?: string;
      description?: string;
      condition_notes?: string;
      accessories_notes?: string;
      visible_defects_notes?: string;
      is_append_only?: boolean;
      dispute_id?: string;
    },
  ): Promise<EvidencePresignResponse> {
    return this.request<EvidencePresignResponse>(
      `/evidence/rentals/${rentalId}/uploads/presign`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  presignDeliveryJobEvidence(
    jobId: string,
    payload: {
      stage: ConditionStage;
      media_type: ItemMediaType;
      filename: string;
      mime_type: string;
      file_size_bytes: number;
      captured_at?: string;
      description?: string;
      visible_defects_notes?: string;
    },
  ): Promise<EvidencePresignResponse> {
    return this.request<EvidencePresignResponse>(
      `/evidence/delivery-jobs/${jobId}/uploads/presign`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  getDeliveryJobEvidence(jobId: string): Promise<RentalEvidence[]> {
    return this.request<RentalEvidence[]>(`/evidence/delivery-jobs/${jobId}`, {
      method: "GET",
    });
  }

  async uploadFileToPresignedUrl(
    presigned: EvidencePresignResponse,
    file: Blob,
  ): Promise<void> {
    const res = await fetch(presigned.upload_url, {
      method: presigned.method,
      headers: presigned.required_headers,
      body: file,
    });
    if (!res.ok) {
      throw new ApiClientError(res.status, {
        code: "STORAGE_UPLOAD_FAILED",
        message: "Direct upload to private storage failed.",
      });
    }
  }

  confirmEvidenceUpload(
    evidenceId: string,
    payload: {
      description?: string;
      condition_notes?: string;
      accessories_notes?: string;
      visible_defects_notes?: string;
      mark_failed?: boolean;
    } = {},
  ): Promise<RentalEvidence> {
    return this.request<RentalEvidence>(`/evidence/${evidenceId}/confirm`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getEvidenceDownloadUrl(
    evidenceId: string,
  ): Promise<EvidenceDownloadUrlResponse> {
    return this.request<EvidenceDownloadUrlResponse>(
      `/evidence/${evidenceId}/download-url`,
      { method: "GET" },
    );
  }

  deleteEvidence(evidenceId: string): Promise<RentalEvidence> {
    return this.request<RentalEvidence>(`/evidence/${evidenceId}`, {
      method: "DELETE",
    });
  }

  confirmEvidenceCheckpoint(
    rentalId: string,
    stage: ConditionStage,
  ): Promise<RentalEvidenceCheckpoint> {
    return this.request<RentalEvidenceCheckpoint>(
      `/evidence/rentals/${rentalId}/checkpoints/${stage}/confirm`,
      { method: "POST" },
    );
  }

  recordEvidenceException(
    rentalId: string,
    stage: ConditionStage,
    reason: EvidenceMissingReason,
    notes: string,
  ): Promise<RentalEvidenceCheckpoint> {
    return this.request<RentalEvidenceCheckpoint>(
      `/evidence/rentals/${rentalId}/checkpoints/${stage}/exception`,
      {
        method: "POST",
        body: JSON.stringify({ reason, notes }),
      },
    );
  }

  createRentalReview(
    rentalId: string,
    payload: {
      target_role?: ReviewSubjectRole;
      delivery_job_id?: string;
      overall_rating: number;
      condition_rating?: number;
      communication_rating?: number;
      punctuality_rating?: number;
      accuracy_rating?: number;
      item_care_rating?: number;
      timeliness_rating?: number;
      professionalism_rating?: number;
      item_handling_rating?: number;
      comment: string;
    },
  ): Promise<RentalReview> {
    return this.request<RentalReview>(`/reviews/rentals/${rentalId}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getRentalReviews(rentalId: string): Promise<RentalReview[]> {
    return this.request<RentalReview[]>(`/reviews/rentals/${rentalId}`, {
      method: "GET",
    });
  }

  getItemReviews(itemId: string): Promise<RentalReview[]> {
    return this.request<RentalReview[]>(`/reviews/items/${itemId}`, {
      method: "GET",
    });
  }

  getUserReviews(
    userId: string,
    subjectRole?: ReviewSubjectRole,
  ): Promise<RentalReview[]> {
    const qs = subjectRole ? `?subject_role=${subjectRole}` : "";
    return this.request<RentalReview[]>(`/reviews/users/${userId}${qs}`, {
      method: "GET",
    });
  }

  reportReview(
    reviewId: string,
    reason: string,
    details?: string,
  ): Promise<ReviewReport> {
    return this.request<ReviewReport>(`/reviews/${reviewId}/report`, {
      method: "POST",
      body: JSON.stringify({ reason, details }),
    });
  }

  createDispute(payload: {
    rental_id: string;
    delivery_job_id?: string;
    category: DisputeCategory;
    title: string;
    description: string;
    evidence_ids?: string[];
  }): Promise<Dispute> {
    return this.request<Dispute>("/disputes", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getMyDisputes(rentalId?: string): Promise<Dispute[]> {
    const query = rentalId ? `?rental_id=${rentalId}` : "";
    return this.request<Dispute[]>(`/disputes${query}`, { method: "GET" });
  }

  getDispute(disputeId: string): Promise<Dispute> {
    return this.request<Dispute>(`/disputes/${disputeId}`, { method: "GET" });
  }

  postDisputeMessage(
    disputeId: string,
    messageText: string,
  ): Promise<Dispute> {
    return this.request<Dispute>(`/disputes/${disputeId}/messages`, {
      method: "POST",
      body: JSON.stringify({
        message_text: messageText,
        is_internal_admin_note: false,
      }),
    });
  }

  attachDisputeEvidence(
    disputeId: string,
    evidenceId: string,
    notes?: string,
  ): Promise<Dispute> {
    return this.request<Dispute>(`/disputes/${disputeId}/evidence`, {
      method: "POST",
      body: JSON.stringify({ evidence_id: evidenceId, notes }),
    });
  }

  getAdminEvidencePolicy(): Promise<EvidenceRequirementConfig> {
    return this.request<EvidenceRequirementConfig>("/admin/evidence/policy", {
      method: "GET",
    });
  }

  updateAdminEvidencePolicy(payload: {
    min_photo_count?: number;
    max_photo_count?: number;
    max_video_count?: number;
    max_file_size_bytes?: number;
    upload_expiry_seconds?: number;
  }): Promise<EvidenceRequirementConfig> {
    return this.request<EvidenceRequirementConfig>("/admin/evidence/policy", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  cleanupExpiredEvidence(): Promise<{ expired_count: number }> {
    return this.request<{ expired_count: number }>(
      "/admin/evidence/cleanup-expired",
      { method: "POST" },
    );
  }

  getAdminReviews(): Promise<RentalReview[]> {
    return this.request<RentalReview[]>("/admin/reviews", { method: "GET" });
  }

  getAdminReviewReports(): Promise<ReviewReport[]> {
    return this.request<ReviewReport[]>("/admin/reviews/reports", {
      method: "GET",
    });
  }

  moderateAdminReview(
    reviewId: string,
    moderationStatus: ReviewModerationStatus,
    moderationNotes?: string,
  ): Promise<RentalReview> {
    return this.request<RentalReview>(`/admin/reviews/${reviewId}/moderate`, {
      method: "PATCH",
      body: JSON.stringify({
        moderation_status: moderationStatus,
        moderation_notes: moderationNotes,
      }),
    });
  }

  getAdminDisputes(params?: {
    status?: DisputeStatus;
    category?: DisputeCategory;
  }): Promise<AdminDispute[]> {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    if (params?.category) query.set("category", params.category);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return this.request<AdminDispute[]>(`/admin/disputes${suffix}`, {
      method: "GET",
    });
  }

  getAdminDispute(disputeId: string): Promise<AdminDispute> {
    return this.request<AdminDispute>(`/admin/disputes/${disputeId}`, {
      method: "GET",
    });
  }

  updateAdminDispute(
    disputeId: string,
    payload: {
      status?: DisputeStatus;
      assigned_admin_id?: string;
      internal_admin_notes?: string;
      additional_info_requested_from?: "OWNER" | "RENTER" | "BOTH";
      additional_info_prompt?: string;
      resolution_summary?: string;
    },
  ): Promise<AdminDispute> {
    return this.request<AdminDispute>(`/admin/disputes/${disputeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  postAdminDisputeMessage(
    disputeId: string,
    messageText: string,
    isInternalAdminNote = false,
  ): Promise<AdminDispute> {
    return this.request<AdminDispute>(`/admin/disputes/${disputeId}/messages`, {
      method: "POST",
      body: JSON.stringify({
        message_text: messageText,
        is_internal_admin_note: isInternalAdminNote,
      }),
    });
  }

  getAdminAuditLogs(): Promise<AdminAuditLog[]> {
    return this.request<AdminAuditLog[]>("/admin/audit-logs", {
      method: "GET",
    });
  }

  getAdminCategories(): Promise<CategoryNode[]> {
    return this.request<CategoryNode[]>("/admin/categories", { method: "GET" });
  }

  createAdminCategory(payload: CategoryCreateRequest): Promise<CategoryNode> {
    return this.request<CategoryNode>("/admin/categories", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  updateAdminCategory(
    categoryId: string,
    payload: CategoryUpdateRequest,
  ): Promise<CategoryNode> {
    return this.request<CategoryNode>(`/admin/categories/${categoryId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  getAdminItems(isActive?: boolean): Promise<ItemSummary[]> {
    const qs =
      isActive === undefined ? "" : `?is_active=${isActive ? "true" : "false"}`;
    return this.request<ItemSummary[]>(`/admin/items${qs}`, { method: "GET" });
  }

  moderateAdminItem(itemId: string, isActive: boolean): Promise<ItemSummary> {
    return this.request<ItemSummary>(
      `/admin/items/${itemId}/moderation?is_active=${isActive ? "true" : "false"}`,
      { method: "PATCH" },
    );
  }

  getAdminRentals(): Promise<RentalAgreement[]> {
    return this.request<RentalAgreement[]>("/admin/rentals", {
      method: "GET",
    });
  }

  getMapConfig(): Promise<MapRuntimeConfig> {
    return this.request<MapRuntimeConfig>("/location/config", {
      method: "GET",
    });
  }

  geocodeAddress(
    query: string,
    city?: string,
    limit = 5,
  ): Promise<GeocodeResponse> {
    const params = new URLSearchParams({ q: query, limit: String(limit) });
    if (city?.trim()) params.set("city", city.trim());
    return this.request<GeocodeResponse>(`/location/geocode?${params.toString()}`, {
      method: "GET",
    });
  }

  getRouteEstimate(params: {
    originLat: number;
    originLng: number;
    destLat: number;
    destLng: number;
  }): Promise<RouteEstimate> {
    const query = new URLSearchParams({
      origin_lat: String(params.originLat),
      origin_lng: String(params.originLng),
      dest_lat: String(params.destLat),
      dest_lng: String(params.destLng),
    });
    return this.request<RouteEstimate>(`/location/route?${query.toString()}`, {
      method: "GET",
    });
  }

  getDeliveryJobTracking(jobId: string): Promise<DeliveryTrackingState> {
    return this.request<DeliveryTrackingState>(
      `/location/delivery-jobs/${jobId}/tracking`,
      { method: "GET" },
    );
  }

  sendDeliveryJobLocation(
    jobId: string,
    payload: PartnerLocationUpdateRequest,
  ): Promise<DeliveryTrackingState> {
    return this.request<DeliveryTrackingState>(
      `/location/delivery-jobs/${jobId}/location`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  getDeliveryTrackingWebSocketUrl(jobId: string): string | null {
    const token = this.getAuthToken?.();
    if (!token) return null;
    const wsBase = this.baseUrl.replace(/^http/, "ws");
    return `${wsBase}/location/ws/delivery-jobs/${jobId}?token=${encodeURIComponent(token)}`;
  }

  // -------------------------------------------------------------------------
  // Auth Sessions & Password Security
  // -------------------------------------------------------------------------

  getSessions(): Promise<AuthSessionSummary[]> {
    return this.request<AuthSessionSummary[]>("/auth/sessions", {
      method: "GET",
    });
  }

  revokeSession(sessionId: string): Promise<void> {
    return this.request<void>(`/auth/sessions/${sessionId}`, {
      method: "DELETE",
    });
  }

  revokeOtherSessions(): Promise<{ revoked_count: number; message: string }> {
    return this.request<{ revoked_count: number; message: string }>(
      "/auth/sessions/revoke-others",
      { method: "POST" },
    );
  }

  changePassword(
    currentPassword: string,
    newPassword: string,
  ): Promise<{ revoked_count: number; message: string }> {
    return this.request<{ revoked_count: number; message: string }>(
      "/auth/change-password",
      {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      },
    );
  }

  // -------------------------------------------------------------------------
  // Unified Profile Dashboard, Public Profile, Preferences & Data Rights
  // -------------------------------------------------------------------------

  getProfileDashboard(): Promise<ProfileDashboard> {
    return this.request<ProfileDashboard>("/users/me/dashboard", {
      method: "GET",
    });
  }

  getPublicProfile(userId: string): Promise<PublicProfile> {
    return this.request<PublicProfile>(`/users/${userId}/public-profile`, {
      method: "GET",
    });
  }

  uploadAvatar(file: File | Blob): Promise<AvatarUploadResult> {
    const mime = file.type || "image/jpeg";
    return this.request<AvatarUploadResult>("/users/me/avatar", {
      method: "POST",
      headers: { "Content-Type": mime },
      body: file,
    });
  }

  getPreferences(): Promise<UserPreferences> {
    return this.request<UserPreferences>("/users/me/preferences", {
      method: "GET",
    });
  }

  updatePreferences(
    payload: Partial<UserPreferences>,
  ): Promise<UserPreferences> {
    return this.request<UserPreferences>("/users/me/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  requestDataExport(): Promise<DataExportRecord> {
    return this.request<DataExportRecord>("/users/me/data-export", {
      method: "POST",
    });
  }

  getDataExports(): Promise<DataExportRecord[]> {
    return this.request<DataExportRecord[]>("/users/me/data-exports", {
      method: "GET",
    });
  }

  requestAccountDeletion(reason: string): Promise<AccountDeletionResponse> {
    return this.request<AccountDeletionResponse>("/users/me/deletion-request", {
      method: "POST",
      body: JSON.stringify({ reason, confirm_phrase: "DELETE_MY_ACCOUNT" }),
    });
  }

  // -------------------------------------------------------------------------
  // Identity, Email & Phone Verifications
  // -------------------------------------------------------------------------

  getMyVerifications(): Promise<UserVerificationRecord[]> {
    return this.request<UserVerificationRecord[]>("/verifications/me", {
      method: "GET",
    });
  }

  requestContactVerification(
    scope: "EMAIL" | "PHONE",
  ): Promise<ContactVerifyAck> {
    return this.request<ContactVerifyAck>("/verifications/contact/request", {
      method: "POST",
      body: JSON.stringify({ scope }),
    });
  }

  confirmContactVerification(
    scope: "EMAIL" | "PHONE",
    code: string,
  ): Promise<UserVerificationRecord> {
    return this.request<UserVerificationRecord>(
      "/verifications/contact/confirm",
      {
        method: "POST",
        body: JSON.stringify({ scope, code }),
      },
    );
  }

  presignIdentityDocument(payload: {
    document_type: "PASSPORT" | "DRIVING_LICENSE" | "NATIONAL_ID" | "PARTNER_ID";
    filename: string;
    mime_type: "image/jpeg" | "image/png" | "image/webp" | "application/pdf";
    file_size_bytes: number;
  }): Promise<VerificationPresignResponse> {
    return this.request<VerificationPresignResponse>(
      "/verifications/identity/presign",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  }

  submitIdentityVerification(
    verificationId: string,
    submittedNote?: string,
  ): Promise<UserVerificationRecord> {
    return this.request<UserVerificationRecord>(
      "/verifications/identity/submit",
      {
        method: "POST",
        body: JSON.stringify({
          verification_id: verificationId,
          submitted_note: submittedNote || undefined,
        }),
      },
    );
  }

  // -------------------------------------------------------------------------
  // Delivery Partner In-App Chat
  // -------------------------------------------------------------------------

  getMyChatConversations(): Promise<DeliveryConversation[]> {
    return this.request<DeliveryConversation[]>("/chat/conversations", {
      method: "GET",
    });
  }

  getDeliveryJobChat(jobId: string): Promise<DeliveryConversation> {
    return this.request<DeliveryConversation>(`/chat/jobs/${jobId}`, {
      method: "GET",
    });
  }

  sendDeliveryChatMessage(
    jobId: string,
    payload: {
      body: string;
      message_type?: ChatMessageType;
      is_quick_reply?: boolean;
      client_message_id?: string;
    },
  ): Promise<ChatMessage> {
    return this.request<ChatMessage>(`/chat/jobs/${jobId}/messages`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  markDeliveryChatRead(
    jobId: string,
  ): Promise<{ conversation_id: string; unread_count: number }> {
    return this.request<{ conversation_id: string; unread_count: number }>(
      `/chat/jobs/${jobId}/read`,
      { method: "POST" },
    );
  }

  reportDeliveryChat(
    jobId: string,
    payload: {
      message_id?: string;
      reason: string;
      details?: string;
      block_chat?: boolean;
    },
  ): Promise<ChatReport> {
    return this.request<ChatReport>(`/chat/jobs/${jobId}/report`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getDeliveryChatWebSocketUrl(jobId: string): string | null {
    const token = this.getAuthToken?.();
    if (!token) return null;
    const wsBase = this.baseUrl.replace(/^http/, "ws");
    return `${wsBase}/chat/ws/jobs/${jobId}?token=${encodeURIComponent(token)}`;
  }

  // -------------------------------------------------------------------------
  // Unified Notifications
  // -------------------------------------------------------------------------

  getNotifications(
    unreadOnly = false,
    limit = 40,
    offset = 0,
  ): Promise<NotificationFeed> {
    const params = new URLSearchParams({
      unread_only: unreadOnly ? "true" : "false",
      limit: String(limit),
      offset: String(offset),
    });
    return this.request<NotificationFeed>(`/notifications?${params.toString()}`, {
      method: "GET",
    });
  }

  markNotificationRead(notificationId: string): Promise<UserNotification> {
    return this.request<UserNotification>(
      `/notifications/${notificationId}/read`,
      { method: "POST" },
    );
  }

  markAllNotificationsRead(): Promise<{ marked_read: number }> {
    return this.request<{ marked_read: number }>("/notifications/read-all", {
      method: "POST",
    });
  }

  // -------------------------------------------------------------------------
  // Admin Trust, Verification, Chat Moderation, Security & Observability
  // -------------------------------------------------------------------------

  getAdminVerifications(
    status?: VerificationStatus,
    scope?: VerificationScope,
  ): Promise<UserVerificationRecord[]> {
    const params = new URLSearchParams();
    if (status) params.set("status", status);
    if (scope) params.set("scope", scope);
    const qs = params.toString();
    return this.request<UserVerificationRecord[]>(
      `/admin/verifications${qs ? `?${qs}` : ""}`,
      { method: "GET" },
    );
  }

  getAdminVerificationDocumentUrl(
    verificationId: string,
    reason: string,
  ): Promise<AdminVerificationDocumentUrl> {
    return this.request<AdminVerificationDocumentUrl>(
      `/admin/verifications/${verificationId}/document-url`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      },
    );
  }

  decideAdminVerification(
    verificationId: string,
    payload: {
      status: "UNDER_REVIEW" | "APPROVED" | "REJECTED" | "RESUBMISSION_REQUIRED";
      rejection_reason?: string;
      note?: string;
    },
  ): Promise<UserVerificationRecord> {
    return this.request<UserVerificationRecord>(
      `/admin/verifications/${verificationId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
    );
  }

  getAdminChatReports(status?: ChatReportStatus): Promise<ChatReport[]> {
    const qs = status ? `?status=${status}` : "";
    return this.request<ChatReport[]>(`/admin/chat/reports${qs}`, {
      method: "GET",
    });
  }

  getAdminChatTranscript(
    reportId: string,
    reason: string,
  ): Promise<ChatMessage[]> {
    return this.request<ChatMessage[]>(
      `/admin/chat/reports/${reportId}/transcript`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      },
    );
  }

  moderateAdminChatReport(
    reportId: string,
    payload: {
      status: "REVIEWED" | "ACTION_TAKEN" | "DISMISSED";
      resolution_notes?: string;
      close_conversation?: boolean;
    },
  ): Promise<ChatReport> {
    return this.request<ChatReport>(`/admin/chat/reports/${reportId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  suspendAdminUser(
    userId: string,
    suspended: boolean,
    reason: string,
  ): Promise<{ user_id: string; suspended: boolean; suspended_at?: string | null }> {
    return this.request<{ user_id: string; suspended: boolean; suspended_at?: string | null }>(
      `/admin/users/${userId}/suspend`,
      {
        method: "POST",
        body: JSON.stringify({ suspended, reason }),
      },
    );
  }

  updateAdminUserScope(
    userId: string,
    adminScope: AdminPermissionScope,
    reason: string,
  ): Promise<{ user_id: string; admin_scope: string }> {
    return this.request<{ user_id: string; admin_scope: string }>(
      `/admin/users/${userId}/admin-scope`,
      {
        method: "PATCH",
        body: JSON.stringify({ admin_scope: adminScope, reason }),
      },
    );
  }

  getAdminSecurityEvents(
    severity?: SecurityEventSeverity,
    limit = 100,
  ): Promise<SecurityEventRecord[]> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (severity) params.set("severity", severity);
    return this.request<SecurityEventRecord[]>(
      `/admin/security/events?${params.toString()}`,
      { method: "GET" },
    );
  }

  getAdminObservabilityMetrics(): Promise<AdminObservabilityMetrics> {
    return this.request<AdminObservabilityMetrics>(
      "/admin/observability/metrics",
      { method: "GET" },
    );
  }

  runAdminRetentionPurge(): Promise<AdminRetentionRunResult> {
    return this.request<AdminRetentionRunResult>("/admin/retention/purge", {
      method: "POST",
    });
  }
}

export function createApiClient(config: ApiClientConfig): AnytimeApiClient {
  return new AnytimeApiClient(config);
}

/**
 * Resolve API base URL cleanly on Next.js server renders and local/Docker builds.
 * Supports dynamic `API_BASE_URL`, Render `ANYTIME_API_HOST` (`fromService`), and `NEXT_PUBLIC_API_BASE_URL`.
 */
export function resolveServerApiBaseUrl(): string {
  const proc = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process;
  const env = proc?.env ?? {};
  if (env.API_BASE_URL?.trim()) {
    return env.API_BASE_URL.trim().replace(/\/+$/, "");
  }
  if (env.ANYTIME_API_HOST?.trim()) {
    const rawHost = env.ANYTIME_API_HOST.trim().replace(/^https?:\/\//, "").replace(/\/+$/, "");
    return `https://${rawHost}/api/v1`;
  }
  if (env.NEXT_PUBLIC_API_BASE_URL?.trim()) {
    return env.NEXT_PUBLIC_API_BASE_URL.trim().replace(/\/+$/, "");
  }
  return "http://localhost:8000/api/v1";
}
