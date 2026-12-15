"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardSkeletonGrid,
  CheckCircleIcon,
  ClockIcon,
  EmptyState,
  Input,
  LayoutGridIcon,
  PackageIcon,
  ProtectedAuthShell,
  RefreshIcon,
  SearchIcon,
  ShieldCheckIcon,
  StatCard,
  TruckIcon,
  UserIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  AdminAuditLog,
  AdminDeliveryMetrics,
  AdminDispute,
  AdminOverview,
  AdminUserSummary,
  DeliveryApprovalStatus,
  DeliveryComplaint,
  DeliveryJob,
  DeliveryPricingConfig,
  DisputeCategory,
  DisputeStatus,
  EvidenceRequirementConfig,
  HandoverVerificationSummary,
  ItemSummary,
  MembershipPlan,
  RentalEvidenceCheckpoint,
  RentalReview,
  ReviewModerationStatus,
  ReviewReport,
} from "@anytime/shared-types";
import { AdminOverviewCharts } from "../components/AdminOverviewCharts";

type AdminTab =
  | "OVERVIEW"
  | "DELIVERY_OPS"
  | "CATALOG"
  | "USERS"
  | "PRICING"
  | "PLANS"
  | "DISPUTES_MODERATION";

export default function AdminWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Internal Admin"
      roleLabel="Admin Only"
      allowedRoles={["ADMIN"]}
      allowRegistration={false}
    >
      <AdminDashboard />
    </ProtectedAuthShell>
  );
}

function AdminDashboard() {
  const { client } = useAuth();
  const [tab, setTab] = useState<AdminTab>("OVERVIEW");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [deliveryMetrics, setDeliveryMetrics] =
    useState<AdminDeliveryMetrics | null>(null);
  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [deliveryJobs, setDeliveryJobs] = useState<DeliveryJob[]>([]);
  const [pricingRules, setPricingRules] = useState<DeliveryPricingConfig[]>([]);
  const [complaints, setComplaints] = useState<DeliveryComplaint[]>([]);
  const [catalogItems, setCatalogItems] = useState<ItemSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [userSearch, setUserSearch] = useState("");
  const [userRoleFilter, setUserRoleFilter] = useState("");
  const [jobSearch, setJobSearch] = useState("");
  const [jobStatusFilter, setJobStatusFilter] = useState("");
  const [catalogSearch, setCatalogSearch] = useState("");

  const [rejectReasons, setRejectReasons] = useState<Record<string, string>>(
    {},
  );
  const [assignPartnerIds, setAssignPartnerIds] = useState<
    Record<string, string>
  >({});
  const [pickupFeeInputs, setPickupFeeInputs] = useState<
    Record<string, string>
  >({});
  const [perKmInputs, setPerKmInputs] = useState<Record<string, string>>({});
  const [jobHandovers, setJobHandovers] = useState<
    Record<string, HandoverVerificationSummary[]>
  >({});

  const [disputes, setDisputes] = useState<AdminDispute[]>([]);
  const [disputeStatusFilter, setDisputeStatusFilter] = useState<string>("");
  const [disputeCategoryFilter, setDisputeCategoryFilter] =
    useState<string>("");
  const [disputeSearch, setDisputeSearch] = useState("");
  const [disputeEvidenceMap, setDisputeEvidenceMap] = useState<
    Record<string, RentalEvidenceCheckpoint[]>
  >({});
  const [adminPreviewUrls, setAdminPreviewUrls] = useState<
    Record<string, { url: string; mediaType: string }>
  >({});
  const [internalNoteInputs, setInternalNoteInputs] = useState<
    Record<string, string>
  >({});
  const [resolutionInputs, setResolutionInputs] = useState<
    Record<string, string>
  >({});
  const [infoPromptInputs, setInfoPromptInputs] = useState<
    Record<string, string>
  >({});
  const [adminReviews, setAdminReviews] = useState<RentalReview[]>([]);
  const [reviewReports, setReviewReports] = useState<ReviewReport[]>([]);
  const [evidencePolicy, setEvidencePolicy] =
    useState<EvidenceRequirementConfig | null>(null);
  const [minPhotoInput, setMinPhotoInput] = useState("1");
  const [maxPhotoInput, setMaxPhotoInput] = useState("8");
  const [auditLogs, setAuditLogs] = useState<AdminAuditLog[]>([]);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [
        overviewRes,
        metricsRes,
        plansRes,
        usersRes,
        jobsRes,
        pricingRes,
        complaintsRes,
        disputesRes,
        reviewsRes,
        reportsRes,
        policyRes,
        auditsRes,
        catalogRes,
      ] = await Promise.all([
        client.getAdminOverview(),
        client.getAdminDeliveryMetrics(),
        client.getAdminPlans(),
        client.getAdminUsers(),
        client.getAdminDeliveryJobs(),
        client.getAdminDeliveryPricing(),
        client.getAdminDeliveryComplaints(),
        client.getAdminDisputes({
          status: (disputeStatusFilter || undefined) as
            | DisputeStatus
            | undefined,
          category: (disputeCategoryFilter || undefined) as
            | DisputeCategory
            | undefined,
        }),
        client.getAdminReviews(),
        client.getAdminReviewReports(),
        client.getAdminEvidencePolicy(),
        client.getAdminAuditLogs(),
        client.discoverItems({ limit: 50 }).catch(() => ({ items: [], total: 0 })),
      ]);
      setOverview(overviewRes);
      setDeliveryMetrics(metricsRes);
      setPlans(plansRes);
      setUsers(usersRes);
      setDeliveryJobs(jobsRes);
      setPricingRules(pricingRes);
      setComplaints(complaintsRes);
      setDisputes(disputesRes);
      setAdminReviews(reviewsRes);
      setReviewReports(reportsRes);
      setEvidencePolicy(policyRes);
      setMinPhotoInput(String(policyRes.min_photo_count));
      setMaxPhotoInput(String(policyRes.max_photo_count));
      setAuditLogs(auditsRes);
      setCatalogItems(catalogRes.items);

      const nextPickup: Record<string, string> = {};
      const nextKm: Record<string, string> = {};
      for (const rule of pricingRes) {
        nextPickup[rule.id] = String(
          Math.round(rule.base_pickup_fee_paise / 100),
        );
        nextKm[rule.id] = String(Math.round(rule.per_km_rate_paise / 100));
      }
      setPickupFeeInputs(nextPickup);
      setPerKmInputs(nextKm);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load admin console.",
      );
    } finally {
      setLoading(false);
    }
  }, [client, disputeCategoryFilter, disputeStatusFilter]);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  const approvedPartners = users.filter(
    (u) =>
      u.roles.includes("DELIVERY_PARTNER") &&
      u.delivery_approval_status === "APPROVED",
  );

  const filteredUsers = users.filter((u) => {
    const q = userSearch.trim().toLowerCase();
    const matchesSearch =
      !q ||
      u.email.toLowerCase().includes(q) ||
      (u.full_name ?? "").toLowerCase().includes(q);
    const matchesRole =
      !userRoleFilter || u.roles.includes(userRoleFilter as AdminUserSummary["active_role"]);
    return matchesSearch && matchesRole;
  });

  const filteredJobs = deliveryJobs.filter((j) => {
    const q = jobSearch.trim().toLowerCase();
    const matchesSearch =
      !q ||
      j.job_code.toLowerCase().includes(q) ||
      j.rental_code.toLowerCase().includes(q) ||
      j.city.toLowerCase().includes(q);
    const matchesStatus = !jobStatusFilter || j.status === jobStatusFilter;
    return matchesSearch && matchesStatus;
  });

  const filteredCatalog = catalogItems.filter((item) => {
    const q = catalogSearch.trim().toLowerCase();
    return (
      !q ||
      item.title.toLowerCase().includes(q) ||
      item.category.toLowerCase().includes(q) ||
      item.city.toLowerCase().includes(q) ||
      item.owner.full_name.toLowerCase().includes(q)
    );
  });

  const filteredDisputes = disputes.filter((d) => {
    const q = disputeSearch.trim().toLowerCase();
    return (
      !q ||
      d.dispute_code.toLowerCase().includes(q) ||
      d.rental_code.toLowerCase().includes(q) ||
      d.title.toLowerCase().includes(q)
    );
  });

  async function togglePlanActive(plan: MembershipPlan) {
    setNotice(null);
    setError(null);
    try {
      await client.updateAdminPlan(plan.id, { is_active: !plan.is_active });
      setNotice(`Updated plan ${plan.code}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update plan.");
    }
  }

  async function updatePartnerStatus(
    userId: string,
    status: DeliveryApprovalStatus,
  ) {
    setNotice(null);
    setError(null);
    try {
      await client.updatePartnerApproval(
        userId,
        status,
        status === "REJECTED"
          ? rejectReasons[userId] || "Did not meet criteria"
          : undefined,
      );
      setNotice(`Updated delivery partner status to ${status}.`);
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update partner.",
      );
    }
  }

  async function handleAssignJob(jobId: string) {
    const partnerId = assignPartnerIds[jobId] || approvedPartners[0]?.id;
    if (!partnerId) {
      setError("No approved delivery partner selected.");
      return;
    }
    setNotice(null);
    setError(null);
    try {
      await client.assignAdminDeliveryJob(jobId, partnerId, 15);
      setNotice("Delivery job offered to selected partner.");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to assign job.");
    }
  }

  async function handleReleaseJob(jobId: string) {
    setNotice(null);
    setError(null);
    try {
      await client.reassignAdminDeliveryJob(jobId);
      setNotice("Delivery job released back to PENDING_ASSIGNMENT.");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to release job.");
    }
  }

  async function handleSavePricing(rule: DeliveryPricingConfig) {
    setNotice(null);
    setError(null);
    try {
      const feePaise = Math.round(
        Number(pickupFeeInputs[rule.id] ?? "49") * 100,
      );
      const kmPaise = Math.round(Number(perKmInputs[rule.id] ?? "10") * 100);
      await client.updateAdminDeliveryPricing(rule.id, {
        base_pickup_fee_paise: feePaise,
        base_return_fee_paise: feePaise,
        per_km_rate_paise: kmPaise,
      });
      setNotice(`Updated pricing rule ${rule.code}.`);
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update pricing.",
      );
    }
  }

  const navItems: Array<{
    key: AdminTab;
    label: string;
    icon: ReactNode;
  }> = [
    { key: "OVERVIEW", label: "Overview", icon: <LayoutGridIcon size={15} /> },
    {
      key: "DELIVERY_OPS",
      label: `Delivery Jobs (${deliveryJobs.length})`,
      icon: <TruckIcon size={15} />,
    },
    {
      key: "DISPUTES_MODERATION",
      label: `Disputes & Reviews (${disputes.length})`,
      icon: <ShieldCheckIcon size={15} />,
    },
    {
      key: "USERS",
      label: `Users & Partners (${users.length})`,
      icon: <UserIcon size={15} />,
    },
    {
      key: "CATALOG",
      label: `Catalog (${catalogItems.length})`,
      icon: <PackageIcon size={15} />,
    },
    { key: "PRICING", label: "Pricing & Complaints", icon: <TruckIcon size={15} /> },
    { key: "PLANS", label: "Membership Plans", icon: <CheckCircleIcon size={15} /> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-xl border border-[#DCE1E5] bg-white p-3 shadow-card lg:flex-row lg:items-center lg:justify-between">
        <nav
          aria-label="Admin Navigation"
          className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0"
        >
          {navItems.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition sm:text-sm ${
                tab === item.key
                  ? "bg-[#172B40] text-white shadow-xs"
                  : "text-[#34495E] hover:bg-[#F2F4F5] hover:text-[#172B40]"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <Button variant="outline" size="sm" onClick={() => void loadAdminData()}>
          <RefreshIcon size={14} /> Refresh Data
        </Button>
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <CardSkeletonGrid
          count={6}
          columnsClass="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
        />
      ) : (
        <>
          {tab === "OVERVIEW" && overview && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <StatCard
                  label="Total Accounts"
                  value={overview.total_users}
                  hint="Unified Owner/Renter + Staff"
                  tone="primary"
                  icon={<UserIcon size={18} />}
                />
                <StatCard
                  label="Active Sessions"
                  value={overview.active_sessions}
                  hint="Non-revoked JWT refresh sessions"
                  tone="neutral"
                  icon={<ShieldCheckIcon size={18} />}
                />
                <StatCard
                  label="Active Memberships"
                  value={overview.active_memberships}
                  hint={`${overview.configured_plans} configurable plans`}
                  tone="success"
                  icon={<CheckCircleIcon size={18} />}
                />
                <StatCard
                  label="Pending Partners"
                  value={overview.pending_delivery_partners}
                  hint="Awaiting KYC / vehicle approval"
                  tone="accent"
                  icon={<ClockIcon size={18} />}
                />
                <StatCard
                  label="Open Disputes"
                  value={
                    disputes.filter(
                      (d) =>
                        d.status === "OPEN" ||
                        d.status === "UNDER_REVIEW" ||
                        d.status === "WAITING_FOR_INFORMATION",
                    ).length
                  }
                  hint={`${reviewReports.length} review report(s)`}
                  tone="danger"
                  icon={<ShieldCheckIcon size={18} />}
                />
              </div>

              {deliveryMetrics && (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
                  <StatCard
                    label="Approved Partners"
                    value={deliveryMetrics.approved_partners}
                    tone="success"
                  />
                  <StatCard
                    label="Total Delivery Jobs"
                    value={deliveryMetrics.total_jobs}
                    tone="primary"
                  />
                  <StatCard
                    label="Active Transit"
                    value={deliveryMetrics.active_jobs}
                    tone="accent"
                  />
                  <StatCard
                    label="Completed Legs"
                    value={deliveryMetrics.completed_jobs}
                    tone="success"
                  />
                  <StatCard
                    label="Failed / Complaints"
                    value={`${deliveryMetrics.failed_jobs} / ${deliveryMetrics.open_complaints}`}
                    tone="danger"
                  />
                  <StatCard
                    label="Completed Fees"
                    value={`₹${(deliveryMetrics.recorded_completed_fees_paise / 100).toFixed(0)}`}
                    tone="primary"
                  />
                </div>
              )}

              <AdminOverviewCharts
                users={users}
                deliveryJobs={deliveryJobs}
                disputes={disputes}
                reviews={adminReviews}
                catalogItems={catalogItems}
              />

              <Card
                title="Recent Admin Audit Trail"
                subtitle="Latest administrative moderation, partner approval, and pricing mutations"
              >
                {auditLogs.length === 0 ? (
                  <EmptyState
                    icon={<ClockIcon size={20} />}
                    title="No Admin Audit Logs Yet"
                    description="Administrative approvals, pricing changes, and dispute rulings are logged automatically."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#DCE1E5] text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                          <th className="py-2 pr-4">Action</th>
                          <th className="py-2 pr-4">Entity</th>
                          <th className="py-2 pr-4">Reference ID</th>
                          <th className="py-2 text-right">Timestamp</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F2F4F5]">
                        {auditLogs.slice(0, 12).map((log) => (
                          <tr key={log.id} className="hover:bg-[#F8FAFB]">
                            <td className="py-2.5 pr-4 font-semibold text-[#172B40]">
                              {log.action}
                            </td>
                            <td className="py-2.5 pr-4 text-[#34495E]">
                              <Badge tone="neutral">{log.entity_type}</Badge>
                            </td>
                            <td className="py-2.5 pr-4 font-mono text-[11px] text-[#5C6873]">
                              {log.entity_id}
                            </td>
                            <td className="py-2.5 text-right text-[#5C6873]">
                              {new Date(log.created_at).toLocaleString()}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === "DELIVERY_OPS" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#DCE1E5] bg-white p-3 shadow-card">
                <div className="relative min-w-[220px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#5C6873]"
                  />
                  <input
                    value={jobSearch}
                    onChange={(e) => setJobSearch(e.target.value)}
                    placeholder="Search Job Code, Rental ID, or City..."
                    className="w-full rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] py-2 pl-9 pr-3 text-sm text-[#252B32] focus:border-[#172B40] focus:outline-none"
                  />
                </div>
                <select
                  value={jobStatusFilter}
                  onChange={(e) => setJobStatusFilter(e.target.value)}
                  className="rounded-lg border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                >
                  <option value="">All Job Statuses</option>
                  <option value="PENDING_ASSIGNMENT">PENDING_ASSIGNMENT</option>
                  <option value="OFFERED">OFFERED</option>
                  <option value="ACCEPTED">ACCEPTED</option>
                  <option value="PARTNER_TO_PICKUP">PARTNER_TO_PICKUP</option>
                  <option value="ITEM_COLLECTED">ITEM_COLLECTED</option>
                  <option value="IN_TRANSIT">IN_TRANSIT</option>
                  <option value="DELIVERED">DELIVERED</option>
                  <option value="RETURNED_TO_ORIGIN">RETURNED_TO_ORIGIN</option>
                  <option value="FAILED">FAILED</option>
                </select>
              </div>

              {filteredJobs.length === 0 ? (
                <EmptyState
                  icon={<TruckIcon size={22} />}
                  title="No Matching Delivery Jobs"
                  description="Adjust filters or wait for rentals to choose optional DELIVERY pickup or return legs."
                />
              ) : (
                filteredJobs.map((job) => (
                  <Card
                    key={job.id}
                    title={`${job.job_code} • ${job.leg_type} (${job.rental_code})`}
                    subtitle={`${job.city} • Delivery Fee: ₹${(
                      job.delivery_fee_paise / 100
                    ).toFixed(0)}`}
                    headerExtra={
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          tone={
                            job.status === "DELIVERED" ||
                            job.status === "RETURNED_TO_ORIGIN"
                              ? "success"
                              : job.status === "FAILED"
                                ? "danger"
                                : "accent"
                          }
                        >
                          {job.status}
                        </Badge>
                        {job.assigned_partner && (
                          <Badge tone="primary">
                            Partner: {job.assigned_partner.display_name}
                          </Badge>
                        )}
                      </div>
                    }
                  >
                    <p className="text-xs text-[#34495E]">
                      <strong>Route:</strong> {job.origin_address} →{" "}
                      {job.destination_address}
                    </p>
                    <div className="mt-3">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void client
                            .getJobHandovers(job.id)
                            .then((res) =>
                              setJobHandovers((prev) => ({
                                ...prev,
                                [job.id]: res,
                              })),
                            )
                            .catch((e) =>
                              setError(
                                e instanceof Error
                                  ? e.message
                                  : "Failed to load handover audit.",
                              ),
                            )
                        }
                      >
                        Inspect Handover Audit
                      </Button>
                      {(jobHandovers[job.id] ?? []).length > 0 && (
                        <div className="mt-2 space-y-1.5 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3 text-xs text-[#34495E]">
                          {jobHandovers[job.id].map((h) => (
                            <div
                              key={h.id}
                              className="flex flex-wrap items-center justify-between gap-2"
                            >
                              <span className="font-semibold text-[#172B40]">
                                {h.handover_type}
                              </span>
                              <span>
                                {h.status} • Attempts {h.attempt_count}/
                                {h.max_attempts}
                                {h.verified_at
                                  ? ` • Verified ${new Date(
                                      h.verified_at,
                                    ).toLocaleString()}`
                                  : ""}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    {(job.status === "PENDING_ASSIGNMENT" ||
                      job.status === "OFFERED" ||
                      job.status === "FAILED") && (
                      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#F2F4F5] pt-3">
                        <select
                          value={
                            assignPartnerIds[job.id] ??
                            approvedPartners[0]?.id ??
                            ""
                          }
                          onChange={(e) =>
                            setAssignPartnerIds((prev) => ({
                              ...prev,
                              [job.id]: e.target.value,
                            }))
                          }
                          className="rounded-lg border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                        >
                          <option value="">Select approved partner</option>
                          {approvedPartners.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.full_name} (
                              {p.delivery_partner_profile?.service_area})
                            </option>
                          ))}
                        </select>
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() => void handleAssignJob(job.id)}
                        >
                          Offer / Assign
                        </Button>
                        {(job.status === "OFFERED" ||
                          job.status === "FAILED") && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => void handleReleaseJob(job.id)}
                          >
                            Reset to Pool
                          </Button>
                        )}
                      </div>
                    )}
                  </Card>
                ))
              )}
            </div>
          )}

          {tab === "CATALOG" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#DCE1E5] bg-white p-3 shadow-card">
                <div className="relative min-w-[240px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#5C6873]"
                  />
                  <input
                    value={catalogSearch}
                    onChange={(e) => setCatalogSearch(e.target.value)}
                    placeholder="Filter active listings by title, category, city, or owner..."
                    className="w-full rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] py-2 pl-9 pr-3 text-sm text-[#252B32] focus:border-[#172B40] focus:outline-none"
                  />
                </div>
                <Badge tone="neutral">
                  {filteredCatalog.length} Active Public Listing(s)
                </Badge>
              </div>

              <Card
                title="Marketplace Catalog Inspector"
                subtitle="Live rental-only listings returned by public catalog API; use Disputes & Moderation to review reported content"
              >
                {filteredCatalog.length === 0 ? (
                  <EmptyState
                    icon={<PackageIcon size={22} />}
                    title="No Catalog Listings Match"
                    description="Adjust search terms or publish listings from an Owner account."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#DCE1E5] text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                          <th className="py-2.5 pr-4">Listing</th>
                          <th className="py-2.5 pr-4">Category</th>
                          <th className="py-2.5 pr-4">Owner</th>
                          <th className="py-2.5 pr-4">Area</th>
                          <th className="py-2.5 pr-4">Daily / Deposit</th>
                          <th className="py-2.5">Fulfillment</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F2F4F5]">
                        {filteredCatalog.map((item) => (
                          <tr key={item.id} className="hover:bg-[#F8FAFB]">
                            <td className="py-3 pr-4 font-semibold text-[#172B40]">
                              {item.title}
                            </td>
                            <td className="py-3 pr-4">
                              <Badge tone="neutral">{item.category}</Badge>
                            </td>
                            <td className="py-3 pr-4 text-[#34495E]">
                              {item.owner.full_name}
                            </td>
                            <td className="py-3 pr-4 text-[#5C6873]">
                              {item.neighborhood
                                ? `${item.neighborhood}, ${item.city}`
                                : item.city}
                            </td>
                            <td className="py-3 pr-4 font-semibold text-[#172B40]">
                              ₹{(item.daily_rate_paise / 100).toFixed(0)}/d • ₹
                              {(item.security_deposit_paise / 100).toFixed(0)}
                            </td>
                            <td className="py-3">
                              <div className="flex flex-wrap gap-1">
                                <Badge tone="success">SELF</Badge>
                                {(item.allows_delivery_pickup ||
                                  item.allows_delivery_return) && (
                                  <Badge tone="accent">DELIVERY</Badge>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === "PRICING" && (
            <div className="space-y-6">
              <div className="grid gap-4 md:grid-cols-2">
                {pricingRules.map((rule) => (
                  <Card
                    key={rule.id}
                    title={`${rule.name} (${rule.code})`}
                    subtitle={`Mode: ${rule.pricing_mode} • City: ${
                      rule.city ?? "Global Default"
                    }`}
                    headerExtra={
                      <Badge tone={rule.is_active ? "success" : "neutral"}>
                        {rule.is_active ? "ACTIVE" : "INACTIVE"}
                      </Badge>
                    }
                  >
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Input
                        label="Base Leg Fee (₹)"
                        type="number"
                        min="0"
                        value={pickupFeeInputs[rule.id] ?? "0"}
                        onChange={(e) =>
                          setPickupFeeInputs((prev) => ({
                            ...prev,
                            [rule.id]: e.target.value,
                          }))
                        }
                      />
                      <Input
                        label="Per-km Rate (₹)"
                        type="number"
                        min="0"
                        value={perKmInputs[rule.id] ?? "0"}
                        onChange={(e) =>
                          setPerKmInputs((prev) => ({
                            ...prev,
                            [rule.id]: e.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mt-4 flex justify-end">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => void handleSavePricing(rule)}
                      >
                        Save Pricing Rule
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>

              <Card title="Delivery Complaints">
                {complaints.length === 0 ? (
                  <EmptyState
                    icon={<CheckCircleIcon size={20} />}
                    title="No Delivery Complaints"
                    description="No transport complaints have been submitted on delivery legs."
                  />
                ) : (
                  <div className="space-y-3">
                    {complaints.map((c) => (
                      <div
                        key={c.id}
                        className="rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-4 text-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#172B40]">
                            {c.reason_code}
                          </span>
                          <Badge tone="accent">{c.status}</Badge>
                        </div>
                        <p className="mt-1 text-[#252B32]">{c.description}</p>
                        {c.status !== "RESOLVED" &&
                          c.status !== "DISMISSED" && (
                            <div className="mt-3 flex gap-2">
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() =>
                                  void client
                                    .updateAdminDeliveryComplaint(
                                      c.id,
                                      "RESOLVED",
                                      "Reviewed and resolved by Admin",
                                    )
                                    .then(() => loadAdminData())
                                }
                              >
                                Mark Resolved
                              </Button>
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() =>
                                  void client
                                    .updateAdminDeliveryComplaint(
                                      c.id,
                                      "DISMISSED",
                                      "Dismissed after review",
                                    )
                                    .then(() => loadAdminData())
                                }
                              >
                                Dismiss
                              </Button>
                            </div>
                          )}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === "PLANS" && (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {plans.map((plan) => (
                <Card
                  key={plan.id}
                  title={`${plan.name} (${plan.code})`}
                  subtitle={`${plan.role_scope} • ${plan.tier}`}
                  headerExtra={
                    <Badge tone={plan.is_active ? "success" : "neutral"}>
                      {plan.is_active ? "ACTIVE" : "INACTIVE"}
                    </Badge>
                  }
                >
                  <p className="text-2xl font-bold text-[#172B40]">
                    ₹{(plan.monthly_price_paise / 100).toFixed(0)}
                    <span className="text-xs font-normal text-[#5C6873]">
                      {" "}
                      / {plan.billing_interval_days}d
                    </span>
                  </p>
                  <p className="mt-2 text-xs text-[#5C6873]">
                    {plan.description}
                  </p>
                  <div className="mt-4 flex justify-end">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void togglePlanActive(plan)}
                    >
                      {plan.is_active ? "Disable Plan" : "Enable Plan"}
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          )}

          {tab === "DISPUTES_MODERATION" && (
            <div className="space-y-6">
              {evidencePolicy && (
                <Card
                  title={`Evidence Policy (${evidencePolicy.code})`}
                  subtitle="DB-configured condition photo/video caps & abandoned upload cleanup"
                >
                  <div className="flex flex-wrap items-end gap-3">
                    <Input
                      label="Min Photos"
                      type="number"
                      min={0}
                      max={20}
                      value={minPhotoInput}
                      onChange={(e) => setMinPhotoInput(e.target.value)}
                    />
                    <Input
                      label="Max Photos"
                      type="number"
                      min={1}
                      max={50}
                      value={maxPhotoInput}
                      onChange={(e) => setMaxPhotoInput(e.target.value)}
                    />
                    <Button
                      variant="primary"
                      onClick={() =>
                        void client
                          .updateAdminEvidencePolicy({
                            min_photo_count: Number(minPhotoInput),
                            max_photo_count: Number(maxPhotoInput),
                          })
                          .then(() => {
                            setNotice("Updated evidence policy limits.");
                            return loadAdminData();
                          })
                          .catch((e) =>
                            setError(
                              e instanceof Error
                                ? e.message
                                : "Failed to update policy.",
                            ),
                          )
                      }
                    >
                      Save Policy
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() =>
                        void client
                          .cleanupExpiredEvidence()
                          .then((res) => {
                            setNotice(
                              `Cleaned up ${res.expired_count} expired upload(s).`,
                            );
                            return loadAdminData();
                          })
                          .catch((e) =>
                            setError(
                              e instanceof Error
                                ? e.message
                                : "Cleanup failed.",
                            ),
                          )
                      }
                    >
                      Cleanup Expired Uploads
                    </Button>
                  </div>
                </Card>
              )}

              <Card
                title="Rental Disputes Queue"
                subtitle="Inspect Rental ID, evidence checkpoints, private internal notes, and record formal resolution"
              >
                <div className="mb-4 flex flex-wrap gap-3">
                  <div className="relative min-w-[200px] flex-1">
                    <SearchIcon
                      size={14}
                      className="pointer-events-none absolute left-3 top-2.5 text-[#5C6873]"
                    />
                    <input
                      value={disputeSearch}
                      onChange={(e) => setDisputeSearch(e.target.value)}
                      placeholder="Search Dispute Code or Rental ID..."
                      className="w-full rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] py-1.5 pl-8 pr-3 text-sm text-[#252B32]"
                    />
                  </div>
                  <select
                    value={disputeStatusFilter}
                    onChange={(e) => setDisputeStatusFilter(e.target.value)}
                    className="rounded-lg border border-[#DCE1E5] bg-white px-3 py-1.5 text-sm text-[#252B32]"
                  >
                    <option value="">All Statuses</option>
                    <option value="OPEN">OPEN</option>
                    <option value="UNDER_REVIEW">UNDER_REVIEW</option>
                    <option value="WAITING_FOR_INFORMATION">
                      WAITING_FOR_INFORMATION
                    </option>
                    <option value="RESOLVED">RESOLVED</option>
                    <option value="REJECTED">REJECTED</option>
                    <option value="CLOSED">CLOSED</option>
                  </select>
                  <select
                    value={disputeCategoryFilter}
                    onChange={(e) => setDisputeCategoryFilter(e.target.value)}
                    className="rounded-lg border border-[#DCE1E5] bg-white px-3 py-1.5 text-sm text-[#252B32]"
                  >
                    <option value="">All Categories</option>
                    <option value="ITEM_DAMAGED">ITEM_DAMAGED</option>
                    <option value="CONDITION_MISMATCH">
                      CONDITION_MISMATCH
                    </option>
                    <option value="MISSING_ACCESSORIES">
                      MISSING_ACCESSORIES
                    </option>
                    <option value="ITEM_NOT_RETURNED">ITEM_NOT_RETURNED</option>
                    <option value="LATE_RETURN">LATE_RETURN</option>
                    <option value="DELIVERY_DAMAGE">DELIVERY_DAMAGE</option>
                    <option value="DELIVERY_FAILURE">DELIVERY_FAILURE</option>
                    <option value="INCOMPLETE_HANDOVER">
                      INCOMPLETE_HANDOVER
                    </option>
                    <option value="OTHER">OTHER</option>
                  </select>
                </div>

                {filteredDisputes.length === 0 ? (
                  <EmptyState
                    icon={<ShieldCheckIcon size={20} />}
                    title="No Matching Disputes"
                    description="No rental disputes match the current filters."
                  />
                ) : (
                  <div className="space-y-4">
                    {filteredDisputes.map((dsp) => (
                      <div
                        key={dsp.id}
                        className="rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-4 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-sm font-bold text-[#172B40]">
                            {dsp.dispute_code} • Rental {dsp.rental_code} •{" "}
                            {dsp.category}
                          </span>
                          <Badge
                            tone={
                              dsp.status === "RESOLVED"
                                ? "success"
                                : dsp.status === "REJECTED" ||
                                    dsp.status === "CLOSED"
                                  ? "neutral"
                                  : "accent"
                            }
                          >
                            {dsp.status}
                          </Badge>
                        </div>
                        <p className="mt-1.5 text-sm font-semibold text-[#252B32]">
                          {dsp.title}
                        </p>
                        <p className="mt-1 text-[#34495E]">{dsp.description}</p>
                        {dsp.internal_admin_notes && (
                          <div className="mt-2 rounded-lg border border-[#DCE1E5] bg-white p-2.5 text-[#172B40]">
                            <strong>Admin-Only Internal Notes:</strong>{" "}
                            {dsp.internal_admin_notes}
                          </div>
                        )}
                        <div className="mt-3 flex flex-wrap gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              void client
                                .getRentalEvidenceCheckpoints(dsp.rental_id)
                                .then((cps) =>
                                  setDisputeEvidenceMap((prev) => ({
                                    ...prev,
                                    [dsp.rental_id]: cps,
                                  })),
                                )
                            }
                          >
                            Inspect Rental Condition Evidence
                          </Button>
                        </div>

                        {(disputeEvidenceMap[dsp.rental_id] ?? []).length >
                          0 && (
                          <div className="mt-3 space-y-2 rounded-xl border border-[#DCE1E5] bg-white p-3">
                            {disputeEvidenceMap[dsp.rental_id].map((cp) => (
                              <div key={cp.id}>
                                <p className="font-semibold text-[#172B40]">
                                  {cp.stage} ({cp.status})
                                  {cp.exception_reason
                                    ? ` — Exception: ${cp.exception_reason}`
                                    : ""}
                                </p>
                                <div className="mt-1.5 space-y-1">
                                  {cp.evidence_items.map((ev) => (
                                    <div
                                      key={ev.id}
                                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#F8FAFB] px-2.5 py-1.5"
                                    >
                                      <span>
                                        [{ev.submitter_role}] {ev.safe_filename}{" "}
                                        ({ev.upload_status})
                                      </span>
                                      {ev.upload_status === "UPLOADED" && (
                                        <Button
                                          variant="outline"
                                          size="sm"
                                          onClick={() =>
                                            void client
                                              .getEvidenceDownloadUrl(ev.id)
                                              .then((res) =>
                                                setAdminPreviewUrls((prev) => ({
                                                  ...prev,
                                                  [ev.id]: {
                                                    url: res.download_url,
                                                    mediaType: ev.media_type,
                                                  },
                                                })),
                                              )
                                          }
                                        >
                                          Signed Preview
                                        </Button>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              </div>
                            ))}
                            {Object.entries(adminPreviewUrls).map(
                              ([evId, p]) => (
                                <div key={evId} className="mt-2">
                                  {p.mediaType === "VIDEO" ? (
                                    <video
                                      controls
                                      src={p.url}
                                      className="max-h-44 rounded-lg border border-[#DCE1E5]"
                                    />
                                  ) : (
                                    // eslint-disable-next-line @next/next/no-img-element
                                    <img
                                      src={p.url}
                                      alt="Evidence"
                                      className="max-h-44 rounded-lg border border-[#DCE1E5]"
                                    />
                                  )}
                                </div>
                              ),
                            )}
                          </div>
                        )}

                        <div className="mt-3 grid gap-2 sm:grid-cols-3">
                          <Input
                            label="Admin Internal Note (Hidden from Users)"
                            value={internalNoteInputs[dsp.id] ?? ""}
                            onChange={(e) =>
                              setInternalNoteInputs((prev) => ({
                                ...prev,
                                [dsp.id]: e.target.value,
                              }))
                            }
                            placeholder="Internal investigation notes"
                          />
                          <Input
                            label="Additional Info Prompt"
                            value={infoPromptInputs[dsp.id] ?? ""}
                            onChange={(e) =>
                              setInfoPromptInputs((prev) => ({
                                ...prev,
                                [dsp.id]: e.target.value,
                              }))
                            }
                            placeholder="Ask owner/renter for info"
                          />
                          <Input
                            label="Resolution / Decision Summary"
                            value={resolutionInputs[dsp.id] ?? ""}
                            onChange={(e) =>
                              setResolutionInputs((prev) => ({
                                ...prev,
                                [dsp.id]: e.target.value,
                              }))
                            }
                            placeholder="Formal decision summary"
                          />
                        </div>
                        <div className="mt-3 flex flex-wrap gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              void client
                                .updateAdminDispute(dsp.id, {
                                  status: "UNDER_REVIEW",
                                  internal_admin_notes:
                                    internalNoteInputs[dsp.id] || undefined,
                                })
                                .then(() => loadAdminData())
                            }
                          >
                            Mark Under Review
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              void client
                                .updateAdminDispute(dsp.id, {
                                  status: "WAITING_FOR_INFORMATION",
                                  additional_info_requested_from: "BOTH",
                                  additional_info_prompt:
                                    infoPromptInputs[dsp.id] ||
                                    "Please upload clarifying evidence.",
                                })
                                .then(() => loadAdminData())
                            }
                          >
                            Request Info
                          </Button>
                          <Button
                            variant="primary"
                            size="sm"
                            onClick={() =>
                              void client
                                .updateAdminDispute(dsp.id, {
                                  status: "RESOLVED",
                                  resolution_summary:
                                    resolutionInputs[dsp.id] ||
                                    "Dispute reviewed and resolved by Admin.",
                                  internal_admin_notes:
                                    internalNoteInputs[dsp.id] || undefined,
                                })
                                .then(() => loadAdminData())
                            }
                          >
                            Resolve Dispute
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              void client
                                .updateAdminDispute(dsp.id, {
                                  status: "REJECTED",
                                  resolution_summary:
                                    resolutionInputs[dsp.id] ||
                                    "Insufficient basis after review.",
                                })
                                .then(() => loadAdminData())
                            }
                          >
                            Reject
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() =>
                              void client
                                .updateAdminDispute(dsp.id, {
                                  status: "CLOSED",
                                })
                                .then(() => loadAdminData())
                            }
                          >
                            Close
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card
                title="Review Moderation & Reported Content"
                subtitle="Inspect flagged rental reviews and hide/remove/approve"
              >
                {adminReviews.length === 0 ? (
                  <EmptyState
                    icon={<CheckCircleIcon size={20} />}
                    title="No Reviews Recorded"
                    description="Completed rental reviews and moderation reports will appear here."
                  />
                ) : (
                  <div className="space-y-3">
                    {adminReviews.map((rev) => {
                      const reports = reviewReports.filter(
                        (r) => r.review_id === rev.id,
                      );
                      return (
                        <div
                          key={rev.id}
                          className="rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3.5 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#172B40]">
                              {rev.reviewer_name} ({rev.reviewer_role}) •{" "}
                              {rev.overall_rating}/5 ★ • Reports:{" "}
                              {reports.length}
                            </span>
                            <Badge tone="accent">{rev.moderation_status}</Badge>
                          </div>
                          <p className="mt-1.5 text-sm text-[#252B32]">
                            {rev.comment}
                          </p>
                          <div className="mt-3 flex flex-wrap gap-2">
                            {(
                              [
                                "PUBLISHED",
                                "HIDDEN",
                                "REMOVED",
                              ] as ReviewModerationStatus[]
                            ).map((statusVal) => (
                              <Button
                                key={statusVal}
                                size="sm"
                                variant={
                                  statusVal === "PUBLISHED"
                                    ? "outline"
                                    : "accent"
                                }
                                onClick={() =>
                                  void client
                                    .moderateAdminReview(
                                      rev.id,
                                      statusVal,
                                      `Set ${statusVal} by Admin`,
                                    )
                                    .then(() => loadAdminData())
                                }
                              >
                                Set {statusVal}
                              </Button>
                            ))}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === "USERS" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#DCE1E5] bg-white p-3 shadow-card">
                <div className="relative min-w-[220px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#5C6873]"
                  />
                  <input
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                    placeholder="Search user name or email..."
                    className="w-full rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] py-2 pl-9 pr-3 text-sm text-[#252B32] focus:border-[#172B40] focus:outline-none"
                  />
                </div>
                <select
                  value={userRoleFilter}
                  onChange={(e) => setUserRoleFilter(e.target.value)}
                  className="rounded-lg border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                >
                  <option value="">All Roles</option>
                  <option value="OWNER">OWNER</option>
                  <option value="RENTER">RENTER</option>
                  <option value="DELIVERY_PARTNER">DELIVERY_PARTNER</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
              </div>

              {filteredUsers.length === 0 ? (
                <EmptyState
                  icon={<UserIcon size={22} />}
                  title="No Accounts Match Filter"
                  description="Clear the search query or role filter to view all registered accounts."
                />
              ) : (
                <div className="space-y-3">
                  {filteredUsers.map((u) => (
                    <Card
                      key={u.id}
                      title={u.full_name || u.email}
                      subtitle={u.email}
                      headerExtra={
                        <div className="flex flex-wrap gap-1.5">
                          {u.roles.map((r) => (
                            <Badge key={r} tone="primary">
                              {r}
                            </Badge>
                          ))}
                          {u.delivery_approval_status && (
                            <Badge
                              tone={
                                u.delivery_approval_status === "APPROVED"
                                  ? "success"
                                  : u.delivery_approval_status === "PENDING"
                                    ? "accent"
                                    : "danger"
                              }
                            >
                              PARTNER: {u.delivery_approval_status}
                            </Badge>
                          )}
                        </div>
                      }
                    >
                      <div className="space-y-3">
                        {u.delivery_partner_profile && (
                          <div className="rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3 text-xs text-[#34495E]">
                            <strong>Vehicle:</strong>{" "}
                            {u.delivery_partner_profile.vehicle_type}
                            {u.delivery_partner_profile.vehicle_details
                              ? ` (${u.delivery_partner_profile.vehicle_details})`
                              : ""}{" "}
                            • <strong>Service Area:</strong>{" "}
                            {u.delivery_partner_profile.service_area} •{" "}
                            <strong>Available:</strong>{" "}
                            {u.delivery_partner_profile.is_available
                              ? "YES"
                              : "NO"}
                          </div>
                        )}
                        {u.roles.includes("DELIVERY_PARTNER") && (
                          <div className="flex flex-wrap items-end gap-2">
                            <Button
                              variant="primary"
                              size="sm"
                              onClick={() =>
                                void updatePartnerStatus(u.id, "APPROVED")
                              }
                            >
                              Approve / Reactivate
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                void updatePartnerStatus(u.id, "SUSPENDED")
                              }
                            >
                              Suspend
                            </Button>
                            <div className="min-w-[200px] flex-1">
                              <Input
                                label="Rejection Reason"
                                value={rejectReasons[u.id] ?? ""}
                                onChange={(e) =>
                                  setRejectReasons((prev) => ({
                                    ...prev,
                                    [u.id]: e.target.value,
                                  }))
                                }
                                placeholder="Reason if rejecting"
                              />
                            </div>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                void updatePartnerStatus(u.id, "REJECTED")
                              }
                            >
                              Reject
                            </Button>
                          </div>
                        )}
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
