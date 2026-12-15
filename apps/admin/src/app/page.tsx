"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  Alert,
  Badge,
  Button,
  CalendarIcon,
  Card,
  CardSkeletonGrid,
  CategoryIcon,
  CheckCircleIcon,
  ClockIcon,
  EmptyState,
  Input,
  LayoutGridIcon,
  PackageIcon,
  PlusIcon,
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
  CategoryNode,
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
  RentalAgreement,
  RentalEvidenceCheckpoint,
  RentalReview,
  ReviewModerationStatus,
  ReviewReport,
} from "@anytime/shared-types";
import { AdminOverviewCharts } from "../components/AdminOverviewCharts";

type AdminTab =
  | "OVERVIEW"
  | "RENTALS"
  | "DELIVERY_OPS"
  | "CATALOG"
  | "CATEGORIES"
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
  const [categories, setCategories] = useState<CategoryNode[]>([]);
  const [adminRentals, setAdminRentals] = useState<RentalAgreement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [userSearch, setUserSearch] = useState("");
  const [userRoleFilter, setUserRoleFilter] = useState("");
  const [jobSearch, setJobSearch] = useState("");
  const [jobStatusFilter, setJobStatusFilter] = useState("");
  const [catalogSearch, setCatalogSearch] = useState("");
  const [catalogStatusFilter, setCatalogStatusFilter] = useState("");
  const [rentalSearch, setRentalSearch] = useState("");
  const [rentalStatusFilter, setRentalStatusFilter] = useState("");

  // Category creation state
  const [catName, setCatName] = useState("");
  const [catSlug, setCatSlug] = useState("");
  const [catParentId, setCatParentId] = useState("");
  const [catIconName, setCatIconName] = useState("package");
  const [catImageUrl, setCatImageUrl] = useState("");
  const [catDescription, setCatDescription] = useState("");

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
        categoriesRes,
        rentalsRes,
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
        client.getAdminItems(),
        client.getAdminCategories(),
        client.getAdminRentals(),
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
      setCatalogItems(catalogRes);
      setCategories(categoriesRes);
      setAdminRentals(rentalsRes);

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
      !userRoleFilter ||
      u.roles.includes(userRoleFilter as AdminUserSummary["active_role"]);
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
    const matchesQ =
      !q ||
      item.title.toLowerCase().includes(q) ||
      item.category.toLowerCase().includes(q) ||
      item.city.toLowerCase().includes(q) ||
      item.owner.full_name.toLowerCase().includes(q);
    const matchesStatus =
      !catalogStatusFilter ||
      (catalogStatusFilter === "ACTIVE" ? item.is_active : !item.is_active);
    return matchesQ && matchesStatus;
  });

  const filteredRentals = adminRentals.filter((r) => {
    const q = rentalSearch.trim().toLowerCase();
    const matchesQ =
      !q ||
      r.rental_code.toLowerCase().includes(q) ||
      r.item_title_snapshot.toLowerCase().includes(q) ||
      r.owner_name.toLowerCase().includes(q) ||
      r.renter_name.toLowerCase().includes(q);
    const matchesStatus = !rentalStatusFilter || r.status === rentalStatusFilter;
    return matchesQ && matchesStatus;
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

  async function handleCreateCategory(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const generatedSlug =
        catSlug.trim() ||
        catName
          .trim()
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/^-|-$/g, "");
      await client.createAdminCategory({
        parent_id: catParentId || null,
        slug: generatedSlug,
        name: catName.trim(),
        icon_name: catIconName.trim() || "package",
        image_url: catImageUrl.trim() || undefined,
        description: catDescription.trim() || undefined,
        sort_order: categories.length + 1,
        is_active: true,
      });
      setCatName("");
      setCatSlug("");
      setCatParentId("");
      setCatImageUrl("");
      setCatDescription("");
      setNotice("Category created in PostgreSQL.");
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to create category.",
      );
    }
  }

  async function handleToggleCategory(cat: CategoryNode) {
    setNotice(null);
    setError(null);
    try {
      await client.updateAdminCategory(cat.id, { is_active: !cat.is_active });
      setNotice(`Category "${cat.name}" is now ${!cat.is_active ? "Active" : "Disabled"}.`);
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update category.",
      );
    }
  }

  async function handleModerateListing(item: ItemSummary) {
    setNotice(null);
    setError(null);
    try {
      await client.moderateAdminItem(item.id, !item.is_active);
      setNotice(
        `Listing "${item.title}" ${!item.is_active ? "restored" : "paused"} by Admin.`,
      );
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to moderate listing.",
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
      key: "RENTALS",
      label: `Rentals (${adminRentals.length})`,
      icon: <CalendarIcon size={15} />,
    },
    {
      key: "DELIVERY_OPS",
      label: `Delivery (${deliveryJobs.length})`,
      icon: <TruckIcon size={15} />,
    },
    {
      key: "CATEGORIES",
      label: `Categories (${categories.length})`,
      icon: <LayoutGridIcon size={15} />,
    },
    {
      key: "CATALOG",
      label: `Moderation (${catalogItems.length})`,
      icon: <PackageIcon size={15} />,
    },
    {
      key: "DISPUTES_MODERATION",
      label: `Disputes (${disputes.length})`,
      icon: <ShieldCheckIcon size={15} />,
    },
    {
      key: "USERS",
      label: `Users (${users.length})`,
      icon: <UserIcon size={15} />,
    },
    { key: "PRICING", label: "Pricing & Complaints", icon: <TruckIcon size={15} /> },
    { key: "PLANS", label: "Plans", icon: <CheckCircleIcon size={15} /> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-card lg:flex-row lg:items-center lg:justify-between">
        <nav
          aria-label="Admin Navigation"
          className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0"
        >
          {navItems.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                tab === item.key
                  ? "bg-[#F5C542] text-[#242424] shadow-xs"
                  : "text-[#737373] hover:bg-[#FFF9E8] hover:text-[#242424]"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <Button variant="outline" size="sm" onClick={() => void loadAdminData()}>
          <RefreshIcon size={14} /> Refresh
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
                  label="Total Rentals"
                  value={adminRentals.length}
                  hint={`${adminRentals.filter((r) => r.status === "ACTIVE").length} currently active`}
                  tone="primary"
                  icon={<CalendarIcon size={18} />}
                />
                <StatCard
                  label="Catalog Listings"
                  value={catalogItems.length}
                  hint={`${categories.length} main categories`}
                  tone="success"
                  icon={<PackageIcon size={18} />}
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
                    label="Delivery Jobs"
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
                    label="Recorded Fees"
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
                subtitle="Latest moderation, category, partner approval, and pricing mutations"
              >
                {auditLogs.length === 0 ? (
                  <EmptyState
                    icon={<ClockIcon size={20} />}
                    title="No Admin Audit Logs Yet"
                    description="Administrative approvals, category edits, and moderation actions appear here."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#EAEAEA] text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          <th className="py-2 pr-4">Action</th>
                          <th className="py-2 pr-4">Entity</th>
                          <th className="py-2 pr-4">Reference ID</th>
                          <th className="py-2 text-right">Timestamp</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#EAEAEA]">
                        {auditLogs.slice(0, 12).map((log) => (
                          <tr key={log.id} className="hover:bg-[#FFF9E8]">
                            <td className="py-2.5 pr-4 font-semibold text-[#242424]">
                              {log.action}
                            </td>
                            <td className="py-2.5 pr-4">
                              <Badge tone="neutral">{log.entity_type}</Badge>
                            </td>
                            <td className="py-2.5 pr-4 font-mono text-[11px] text-[#737373]">
                              {log.entity_id}
                            </td>
                            <td className="py-2.5 text-right text-[#737373]">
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

          {tab === "RENTALS" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-card">
                <div className="relative min-w-[220px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                  />
                  <input
                    value={rentalSearch}
                    onChange={(e) => setRentalSearch(e.target.value)}
                    placeholder="Search Rental ID, item title, owner, or renter..."
                    className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424]"
                  />
                </div>
                <select
                  value={rentalStatusFilter}
                  onChange={(e) => setRentalStatusFilter(e.target.value)}
                  className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                >
                  <option value="">All Rental Statuses</option>
                  <option value="CONFIRMED">CONFIRMED</option>
                  <option value="PICKUP_PENDING">PICKUP_PENDING</option>
                  <option value="ACTIVE">ACTIVE</option>
                  <option value="RETURN_PENDING">RETURN_PENDING</option>
                  <option value="RETURNED">RETURNED</option>
                  <option value="COMPLETED">COMPLETED</option>
                  <option value="CANCELLED">CANCELLED</option>
                </select>
              </div>

              <Card
                title="Platform Rental Monitoring"
                subtitle="Read-only monitoring across all confirmed, active, returned, and cancelled rental agreements"
              >
                {filteredRentals.length === 0 ? (
                  <EmptyState
                    icon={<CalendarIcon size={22} />}
                    title="No Matching Rentals"
                    description="Adjust status filters or wait for participants to confirm agreements."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#EAEAEA] text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          <th className="py-2.5 pr-4">Rental ID</th>
                          <th className="py-2.5 pr-4">Item</th>
                          <th className="py-2.5 pr-4">Owner ↔ Renter</th>
                          <th className="py-2.5 pr-4">Fulfillment</th>
                          <th className="py-2.5 pr-4">Agreed Total</th>
                          <th className="py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#EAEAEA]">
                        {filteredRentals.map((r) => (
                          <tr key={r.id} className="hover:bg-[#FFF9E8]">
                            <td className="py-3 pr-4 font-mono font-bold text-[#242424]">
                              {r.rental_code}
                            </td>
                            <td className="py-3 pr-4 font-semibold text-[#242424]">
                              {r.item_title_snapshot}
                            </td>
                            <td className="py-3 pr-4 text-[#737373]">
                              {r.owner_name} → {r.renter_name}
                            </td>
                            <td className="py-3 pr-4">
                              <Badge tone="neutral">
                                {r.pickup_mode} / {r.return_mode}
                              </Badge>
                            </td>
                            <td className="py-3 pr-4 font-bold text-[#242424]">
                              ₹{(r.agreed_total_rental_paise / 100).toFixed(0)}
                            </td>
                            <td className="py-3">
                              <Badge
                                tone={
                                  r.status === "ACTIVE" ||
                                  r.status === "RETURNED" ||
                                  r.status === "COMPLETED"
                                    ? "success"
                                    : r.status === "CANCELLED"
                                      ? "neutral"
                                      : "accent"
                                }
                              >
                                {r.status}
                              </Badge>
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

          {tab === "CATEGORIES" && (
            <div className="space-y-6">
              <Card
                title="Create Category or Subcategory"
                subtitle="Categories created here immediately populate homepage tiles, owner wizards, and renter filters"
              >
                <form
                  onSubmit={handleCreateCategory}
                  className="grid gap-3 md:grid-cols-3"
                >
                  <Input
                    label="Category Name"
                    value={catName}
                    onChange={(e) => setCatName(e.target.value)}
                    placeholder="e.g. Cinema Cameras"
                    required
                  />
                  <Input
                    label="Slug (Optional)"
                    value={catSlug}
                    onChange={(e) => setCatSlug(e.target.value)}
                    placeholder="cinema-cameras"
                  />
                  <div className="space-y-1.5">
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                      Parent Category
                    </label>
                    <select
                      value={catParentId}
                      onChange={(e) => setCatParentId(e.target.value)}
                      className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                    >
                      <option value="">Top-Level Main Category</option>
                      {categories.map((cat) => (
                        <option key={cat.id} value={cat.id}>
                          Subcategory under {cat.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <Input
                    label="Icon Key"
                    value={catIconName}
                    onChange={(e) => setCatIconName(e.target.value)}
                    placeholder="camera, gamepad, mic, wrench..."
                  />
                  <Input
                    label="Image URL (Optional)"
                    value={catImageUrl}
                    onChange={(e) => setCatImageUrl(e.target.value)}
                    placeholder="/images/categories/cameras-drones.jpg"
                  />
                  <Input
                    label="Description"
                    value={catDescription}
                    onChange={(e) => setCatDescription(e.target.value)}
                    placeholder="Short marketplace subtitle"
                  />
                  <div className="md:col-span-3">
                    <Button type="submit" variant="primary">
                      <PlusIcon size={15} /> Create Category
                    </Button>
                  </div>
                </form>
              </Card>

              <div className="grid gap-4 md:grid-cols-2">
                {categories.map((cat) => (
                  <Card
                    key={cat.id}
                    title={cat.name}
                    subtitle={`Slug: ${cat.slug} • Attributes: ${cat.attribute_schema.length} • Items: ${cat.item_count}`}
                    headerExtra={
                      <div className="flex items-center gap-2">
                        <Badge tone={cat.is_active ? "success" : "neutral"}>
                          {cat.is_active ? "ACTIVE" : "DISABLED"}
                        </Badge>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleToggleCategory(cat)}
                        >
                          {cat.is_active ? "Disable" : "Enable"}
                        </Button>
                      </div>
                    }
                  >
                    <div className="flex items-center gap-2 text-xs text-[#737373]">
                      <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#FFF1BD] text-[#242424]">
                        <CategoryIcon name={cat.icon_name} size={15} />
                      </span>
                      <span>{cat.description ?? "No description"}</span>
                    </div>
                    {cat.subcategories.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[#EAEAEA] pt-3">
                        {cat.subcategories.map((sub) => (
                          <Badge key={sub.id} tone="neutral">
                            {sub.name}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </Card>
                ))}
              </div>
            </div>
          )}

          {tab === "DELIVERY_OPS" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-card">
                <div className="relative min-w-[220px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                  />
                  <input
                    value={jobSearch}
                    onChange={(e) => setJobSearch(e.target.value)}
                    placeholder="Search Job Code, Rental ID, or City..."
                    className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424]"
                  />
                </div>
                <select
                  value={jobStatusFilter}
                  onChange={(e) => setJobStatusFilter(e.target.value)}
                  className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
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
                    <p className="text-xs text-[#242424]">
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
                        <div className="mt-2 space-y-1.5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
                          {jobHandovers[job.id].map((h) => (
                            <div
                              key={h.id}
                              className="flex flex-wrap items-center justify-between gap-2"
                            >
                              <span className="font-semibold text-[#242424]">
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
                      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#EAEAEA] pt-3">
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
                          className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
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
              <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-card">
                <div className="relative min-w-[240px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                  />
                  <input
                    value={catalogSearch}
                    onChange={(e) => setCatalogSearch(e.target.value)}
                    placeholder="Filter listings by title, category, city, or owner..."
                    className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424]"
                  />
                </div>
                <select
                  value={catalogStatusFilter}
                  onChange={(e) => setCatalogStatusFilter(e.target.value)}
                  className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                >
                  <option value="">All Statuses</option>
                  <option value="ACTIVE">Active Only</option>
                  <option value="PAUSED">Paused Only</option>
                </select>
              </div>

              <Card
                title="Listing Moderation Queue"
                subtitle="Inspect owner listings across the marketplace and pause or restore violating listings"
              >
                {filteredCatalog.length === 0 ? (
                  <EmptyState
                    icon={<PackageIcon size={22} />}
                    title="No Listings Match Filter"
                    description="Adjust search terms or publish listings from an Owner account."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#EAEAEA] text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          <th className="py-2.5 pr-4">Listing</th>
                          <th className="py-2.5 pr-4">Category</th>
                          <th className="py-2.5 pr-4">Owner</th>
                          <th className="py-2.5 pr-4">Area</th>
                          <th className="py-2.5 pr-4">Rate / Deposit</th>
                          <th className="py-2.5 pr-4">Status</th>
                          <th className="py-2.5 text-right">Moderation</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#EAEAEA]">
                        {filteredCatalog.map((item) => (
                          <tr key={item.id} className="hover:bg-[#FFF9E8]">
                            <td className="py-3 pr-4 font-bold text-[#242424]">
                              {item.title}
                            </td>
                            <td className="py-3 pr-4">
                              <Badge tone="neutral">
                                {item.category}
                                {item.subcategory_name
                                  ? ` • ${item.subcategory_name}`
                                  : ""}
                              </Badge>
                            </td>
                            <td className="py-3 pr-4 text-[#242424]">
                              {item.owner.full_name}
                            </td>
                            <td className="py-3 pr-4 text-[#737373]">
                              {item.neighborhood
                                ? `${item.neighborhood}, ${item.city}`
                                : item.city}
                            </td>
                            <td className="py-3 pr-4 font-semibold text-[#242424]">
                              ₹{(item.daily_rate_paise / 100).toFixed(0)}/d • ₹
                              {(item.security_deposit_paise / 100).toFixed(0)}
                            </td>
                            <td className="py-3 pr-4">
                              <Badge
                                tone={item.is_active ? "success" : "danger"}
                              >
                                {item.is_active ? "ACTIVE" : "PAUSED"}
                              </Badge>
                            </td>
                            <td className="py-3 text-right">
                              <Button
                                size="sm"
                                variant={item.is_active ? "outline" : "primary"}
                                onClick={() => void handleModerateListing(item)}
                              >
                                {item.is_active ? "Pause Listing" : "Restore"}
                              </Button>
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
                        className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-[#242424]">
                            {c.reason_code}
                          </span>
                          <Badge tone="accent">{c.status}</Badge>
                        </div>
                        <p className="mt-1 text-[#242424]">{c.description}</p>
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
                  <p className="text-2xl font-extrabold text-[#242424]">
                    ₹{(plan.monthly_price_paise / 100).toFixed(0)}
                    <span className="text-xs font-normal text-[#737373]">
                      {" "}
                      / {plan.billing_interval_days}d
                    </span>
                  </p>
                  <p className="mt-2 text-xs text-[#737373]">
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
                      className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                    />
                    <input
                      value={disputeSearch}
                      onChange={(e) => setDisputeSearch(e.target.value)}
                      placeholder="Search Dispute Code or Rental ID..."
                      className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-1.5 pl-8 pr-3 text-sm text-[#242424]"
                    />
                  </div>
                  <select
                    value={disputeStatusFilter}
                    onChange={(e) => setDisputeStatusFilter(e.target.value)}
                    className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-1.5 text-sm text-[#242424]"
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
                    className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-1.5 text-sm text-[#242424]"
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
                        className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-sm font-bold text-[#242424]">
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
                        <p className="mt-1.5 text-sm font-semibold text-[#242424]">
                          {dsp.title}
                        </p>
                        <p className="mt-1 text-[#737373]">{dsp.description}</p>
                        {dsp.internal_admin_notes && (
                          <div className="mt-2 rounded-xl border border-[#EAEAEA] bg-white p-2.5 text-[#242424]">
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
                          <div className="mt-3 space-y-2 rounded-xl border border-[#EAEAEA] bg-white p-3">
                            {disputeEvidenceMap[dsp.rental_id].map((cp) => (
                              <div key={cp.id}>
                                <p className="font-semibold text-[#242424]">
                                  {cp.stage} ({cp.status})
                                  {cp.exception_reason
                                    ? ` — Exception: ${cp.exception_reason}`
                                    : ""}
                                </p>
                                <div className="mt-1.5 space-y-1">
                                  {cp.evidence_items.map((ev) => (
                                    <div
                                      key={ev.id}
                                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#FFF9E8] px-2.5 py-1.5"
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
                                      className="max-h-44 rounded-lg border border-[#EAEAEA]"
                                    />
                                  ) : (
                                    // eslint-disable-next-line @next/next/no-img-element
                                    <img
                                      src={p.url}
                                      alt="Evidence"
                                      className="max-h-44 rounded-lg border border-[#EAEAEA]"
                                    />
                                  )}
                                </div>
                              ),
                            )}
                          </div>
                        )}

                        <div className="mt-3 grid gap-2 sm:grid-cols-3">
                          <Input
                            label="Admin Internal Note (Hidden)"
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
                    description="Completed rental reviews and moderation reports appear here."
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
                          className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-[#242424]">
                              {rev.reviewer_name} ({rev.reviewer_role}) •{" "}
                              {rev.overall_rating}/5 ★ • Reports:{" "}
                              {reports.length}
                            </span>
                            <Badge tone="accent">{rev.moderation_status}</Badge>
                          </div>
                          <p className="mt-1.5 text-sm text-[#242424]">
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
              <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-card">
                <div className="relative min-w-[220px] flex-1">
                  <SearchIcon
                    size={15}
                    className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
                  />
                  <input
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                    placeholder="Search user name or email..."
                    className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424]"
                  />
                </div>
                <select
                  value={userRoleFilter}
                  onChange={(e) => setUserRoleFilter(e.target.value)}
                  className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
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
                          <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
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
