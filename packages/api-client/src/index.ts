import type {
  AdminAuditLog,
  AdminDeliveryMetrics,
  AdminDispute,
  AdminOverview,
  AdminUserSummary,
  ApiErrorPayload,
  AuthOtpAckResponse,
  AuthOtpPurpose,
  AuthOtpVerifyResponse,
  AuthResponse,
  AvailabilityBlock,
  AvailabilityBlockCreateRequest,
  CategoryCreateRequest,
  CategoryNode,
  CategoryUpdateRequest,
  ConditionStage,
  ConfirmNegotiationResponse,
  CounterOfferCreate,
  DeliveryApprovalStatus,
  DeliveryComplaint,
  DeliveryComplaintStatus,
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
  PartnerLocationUpdateRequest,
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
  RouteEstimate,
  SwitchRoleResponse,
  UpdateDeliveryPartnerProfileRequest,
  UpdateProfileRequest,
  UserMembership,
  UserRole,
  UserSummary,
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

  constructor(config: ApiClientConfig) {
    this.baseUrl = config.baseUrl.replace(/\/+$/, "");
    this.getAuthToken = config.getAuthToken;
  }

  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && init.body) {
      headers.set("Content-Type", "application/json");
    }

    const token = this.getAuthToken?.();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const response = await fetch(`${this.baseUrl}${normalizedPath}`, {
      ...init,
      headers,
    });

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
      overall_rating: number;
      condition_rating?: number;
      communication_rating?: number;
      punctuality_rating?: number;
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
}

export function createApiClient(config: ApiClientConfig): AnytimeApiClient {
  return new AnytimeApiClient(config);
}
