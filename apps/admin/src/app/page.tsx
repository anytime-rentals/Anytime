"use client";

import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  Alert,
  Badge,
  Button,
  CalendarIcon,
  CameraIcon,
  Card,
  CardSkeletonGrid,
  CategoryIcon,
  CheckCircleIcon,
  ClockIcon,
  DataTable,
  EmptyState,
  Input,
  LayoutGridIcon,
  LockIcon,
  MessageSquareIcon,
  NotificationBellMenu,
  PackageIcon,
  PlusIcon,
  ProtectedAuthShell,
  RefreshIcon,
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
import { AdminTrustSecurityPanel } from "../components/AdminTrustSecurityPanel";

type AdminTab =
  | "OVERVIEW"
  | "RENTALS"
  | "DELIVERY_OPS"
  | "CATEGORIES"
  | "CATALOG"
  | "DISPUTES_MODERATION"
  | "VERIFICATIONS"
  | "CHAT_REPORTS"
  | "SECURITY_OBS"
  | "USERS"
  | "PRICING"
  | "PLANS";

export default function AdminWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Internal Admin"
      roleLabel="Admin Console"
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
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);

  const [jobSearch, setJobSearch] = useState("");
  const [jobStatusFilter, setJobStatusFilter] = useState("");
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);

  const [catalogSearch, setCatalogSearch] = useState("");
  const [catalogStatusFilter, setCatalogStatusFilter] = useState("");
  const [rentalSearch, setRentalSearch] = useState("");
  const [rentalStatusFilter, setRentalStatusFilter] = useState("");
  const [auditSearch, setAuditSearch] = useState("");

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
  const [selectedDisputeId, setSelectedDisputeId] = useState<string | null>(
    null,
  );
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

  const filteredAudits = auditLogs.filter((log) => {
    const q = auditSearch.trim().toLowerCase();
    return (
      !q ||
      log.action.toLowerCase().includes(q) ||
      log.entity_type.toLowerCase().includes(q) ||
      log.entity_id.toLowerCase().includes(q)
    );
  });

  const selectedJob =
    filteredJobs.find((j) => j.id === selectedJobId) ??
    filteredJobs[0] ??
    null;
  const selectedPartnerUser =
    filteredUsers.find((u) => u.id === selectedUserId) ??
    filteredUsers.find((u) => u.roles.includes("DELIVERY_PARTNER")) ??
    null;
  const selectedDispute =
    filteredDisputes.find((d) => d.id === selectedDisputeId) ??
    filteredDisputes[0] ??
    null;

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
      setNotice(
        `Category "${cat.name}" is now ${!cat.is_active ? "Active" : "Disabled"}.`,
      );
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

  const navGroups: Array<{
    group: string;
    items: Array<{
      key: AdminTab;
      label: string;
      count?: number;
      icon: ReactNode;
    }>;
  }> = [
    {
      group: "Operations",
      items: [
        { key: "OVERVIEW", label: "Overview", icon: <LayoutGridIcon size={15} /> },
        {
          key: "RENTALS",
          label: "Rentals",
          count: adminRentals.length,
          icon: <CalendarIcon size={15} />,
        },
        {
          key: "DELIVERY_OPS",
          label: "Delivery Pipeline",
          count: deliveryJobs.length,
          icon: <TruckIcon size={15} />,
        },
      ],
    },
    {
      group: "Catalog",
      items: [
        {
          key: "CATEGORIES",
          label: "Categories",
          count: categories.length,
          icon: <LayoutGridIcon size={15} />,
        },
        {
          key: "CATALOG",
          label: "Listing Moderation",
          count: catalogItems.length,
          icon: <PackageIcon size={15} />,
        },
      ],
    },
    {
      group: "Trust & Config",
      items: [
        {
          key: "DISPUTES_MODERATION",
          label: "Disputes & Reviews",
          count: disputes.length,
          icon: <ShieldCheckIcon size={15} />,
        },
        {
          key: "VERIFICATIONS",
          label: "Verifications (KYC)",
          icon: <ShieldCheckIcon size={15} />,
        },
        {
          key: "CHAT_REPORTS",
          label: "Chat Moderation",
          icon: <MessageSquareIcon size={15} />,
        },
        {
          key: "SECURITY_OBS",
          label: "Security & Metrics",
          icon: <LockIcon size={15} />,
        },
        {
          key: "USERS",
          label: "Users & Partners",
          count: users.length,
          icon: <UserIcon size={15} />,
        },
        {
          key: "PRICING",
          label: "Delivery Pricing",
          count: complaints.length,
          icon: <TruckIcon size={15} />,
        },
        {
          key: "PLANS",
          label: "Membership Plans",
          count: plans.length,
          icon: <CheckCircleIcon size={15} />,
        },
      ],
    },
  ];

  const flatNavItems = navGroups.flatMap((g) => g.items);

  return (
    <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
      {/* Left SaaS Sidebar Rail (Desktop) + Responsive Wrap Pills (Mobile/Tablet) */}
      <aside className="min-w-0 lg:sticky lg:top-20 lg:w-60 lg:shrink-0">
        <nav
          aria-label="Admin Sidebar Navigation"
          className="hidden space-y-5 rounded-xl border border-[#EAEAEA] bg-white p-3.5 lg:block"
        >
          {navGroups.map((group) => (
            <div key={group.group} className="space-y-1">
              <p className="px-2.5 text-[10px] font-bold uppercase tracking-wider text-[#737373]">
                {group.group}
              </p>
              {group.items.map((item) => {
                const active = tab === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => setTab(item.key)}
                    className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-xs font-semibold transition ${
                      active
                        ? "bg-[#F5C542] text-[#242424]"
                        : "text-[#737373] hover:bg-[#FFF9E8] hover:text-[#242424]"
                    }`}
                  >
                    <span className="flex items-center gap-2">
                      {item.icon}
                      <span>{item.label}</span>
                    </span>
                    {item.count !== undefined && (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                          active
                            ? "bg-white/80 text-[#242424]"
                            : "bg-[#FFF9E8] text-[#737373]"
                        }`}
                      >
                        {item.count}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        <nav
          aria-label="Admin Mobile Navigation"
          className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[#EAEAEA] bg-white p-2 lg:hidden"
        >
          {flatNavItems.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                tab === item.key
                  ? "bg-[#F5C542] text-[#242424]"
                  : "text-[#737373] hover:bg-[#FFF9E8]"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
      </aside>

      {/* Main Operations Workspace */}
      <div className="min-w-0 flex-1 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EAEAEA] bg-white px-5 py-3.5">
          <div>
            <h1 className="text-lg font-extrabold tracking-tight text-[#242424]">
              {flatNavItems.find((i) => i.key === tab)?.label ?? "Admin Overview"}
            </h1>
            <p className="text-xs text-[#737373]">
              Live PostgreSQL operations, catalog moderation, RBAC, and audit
              controls
            </p>
          </div>
          <div className="flex items-center gap-2">
            <NotificationBellMenu
              client={client}
              onNavigate={() => setTab("DISPUTES_MODERATION")}
            />
            <Button
              variant="outline"
              size="sm"
              onClick={() => void loadAdminData()}
            >
              <RefreshIcon size={14} /> Refresh Data
            </Button>
          </div>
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
              <div className="space-y-5">
                <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-5">
                  <StatCard
                    label="Total Accounts"
                    value={overview.total_users}
                    hint="Unified Owner/Renter + Staff"
                    tone="primary"
                    icon={<UserIcon size={17} />}
                  />
                  <StatCard
                    label="Rental Agreements"
                    value={adminRentals.length}
                    hint={`${adminRentals.filter((r) => r.status === "ACTIVE").length} currently active`}
                    tone="primary"
                    icon={<CalendarIcon size={17} />}
                  />
                  <StatCard
                    label="Catalog Listings"
                    value={catalogItems.length}
                    hint={`${categories.length} main categories`}
                    tone="success"
                    icon={<PackageIcon size={17} />}
                  />
                  <StatCard
                    label="Pending Partners"
                    value={overview.pending_delivery_partners}
                    hint="Awaiting KYC approval"
                    tone="accent"
                    icon={<ClockIcon size={17} />}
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
                    hint={`${reviewReports.length} flagged review(s)`}
                    tone="danger"
                    icon={<ShieldCheckIcon size={17} />}
                  />
                </div>

                {deliveryMetrics && (
                  <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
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

                <div className="space-y-2">
                  <p className="text-xs font-bold uppercase tracking-wider text-[#737373]">
                    Recent Admin Audit Trail
                  </p>
                  <DataTable
                    rows={filteredAudits}
                    getRowKey={(l) => l.id}
                    searchValue={auditSearch}
                    onSearchChange={setAuditSearch}
                    searchPlaceholder="Filter audit actions or entity IDs..."
                    pageSize={8}
                    emptyTitle="No Admin Audit Logs Yet"
                    emptyDescription="Partner approvals, category edits, and moderation actions appear here."
                    columns={[
                      {
                        key: "action",
                        header: "Action",
                        sortValue: (l) => l.action,
                        render: (l) => (
                          <span className="font-semibold text-[#242424]">
                            {l.action}
                          </span>
                        ),
                      },
                      {
                        key: "entity_type",
                        header: "Entity",
                        sortValue: (l) => l.entity_type,
                        render: (l) => (
                          <Badge tone="neutral">{l.entity_type}</Badge>
                        ),
                      },
                      {
                        key: "entity_id",
                        header: "Reference ID",
                        render: (l) => (
                          <span className="font-mono text-[11px] text-[#737373]">
                            {l.entity_id}
                          </span>
                        ),
                      },
                      {
                        key: "created_at",
                        header: "Timestamp",
                        align: "right",
                        sortValue: (l) => l.created_at,
                        render: (l) => (
                          <span className="text-[#737373]">
                            {new Date(l.created_at).toLocaleString()}
                          </span>
                        ),
                      },
                    ]}
                  />
                </div>
              </div>
            )}

            {tab === "RENTALS" && (
              <DataTable
                rows={filteredRentals}
                getRowKey={(r) => r.id}
                searchValue={rentalSearch}
                onSearchChange={setRentalSearch}
                searchPlaceholder="Search Rental ID, item title, owner, or renter..."
                emptyTitle="No Matching Rentals"
                emptyDescription="Adjust status filters or wait for participants to confirm agreements."
                filterSlot={
                  <select
                    aria-label="Filter rental status"
                    value={rentalStatusFilter}
                    onChange={(e) => setRentalStatusFilter(e.target.value)}
                    className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-medium text-[#242424]"
                  >
                    <option value="">All Statuses</option>
                    <option value="CONFIRMED">CONFIRMED</option>
                    <option value="PICKUP_PENDING">PICKUP_PENDING</option>
                    <option value="ACTIVE">ACTIVE</option>
                    <option value="RETURN_PENDING">RETURN_PENDING</option>
                    <option value="RETURNED">RETURNED</option>
                    <option value="COMPLETED">COMPLETED</option>
                    <option value="CANCELLED">CANCELLED</option>
                  </select>
                }
                columns={[
                  {
                    key: "rental_code",
                    header: "Rental ID",
                    sortValue: (r) => r.rental_code,
                    render: (r) => (
                      <span className="font-mono font-bold text-[#242424]">
                        {r.rental_code}
                      </span>
                    ),
                  },
                  {
                    key: "item",
                    header: "Item Snapshot",
                    sortValue: (r) => r.item_title_snapshot,
                    render: (r) => (
                      <span className="font-semibold text-[#242424]">
                        {r.item_title_snapshot}
                      </span>
                    ),
                  },
                  {
                    key: "parties",
                    header: "Owner ↔ Renter",
                    render: (r) => (
                      <span className="text-[#737373]">
                        {r.owner_name} → {r.renter_name}
                      </span>
                    ),
                  },
                  {
                    key: "modes",
                    header: "Fulfillment",
                    render: (r) => (
                      <Badge tone="neutral">
                        {r.pickup_mode} / {r.return_mode}
                      </Badge>
                    ),
                  },
                  {
                    key: "total",
                    header: "Agreed Total",
                    align: "right",
                    sortValue: (r) => r.agreed_total_rental_paise,
                    render: (r) => (
                      <span className="font-bold text-[#242424]">
                        ₹{(r.agreed_total_rental_paise / 100).toFixed(0)}
                      </span>
                    ),
                  },
                  {
                    key: "status",
                    header: "Status",
                    sortValue: (r) => r.status,
                    render: (r) => (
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
                    ),
                  },
                ]}
              />
            )}

            {tab === "DELIVERY_OPS" && (
              <div className="space-y-5">
                <DataTable
                  rows={filteredJobs}
                  getRowKey={(j) => j.id}
                  searchValue={jobSearch}
                  onSearchChange={setJobSearch}
                  searchPlaceholder="Search Job Code, Rental ID, or City..."
                  emptyTitle="No Matching Delivery Jobs"
                  emptyDescription="Adjust filters or wait for rentals to choose optional DELIVERY legs."
                  filterSlot={
                    <select
                      aria-label="Filter delivery job status"
                      value={jobStatusFilter}
                      onChange={(e) => setJobStatusFilter(e.target.value)}
                      className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-medium text-[#242424]"
                    >
                      <option value="">All Statuses</option>
                      <option value="PENDING_ASSIGNMENT">
                        PENDING_ASSIGNMENT
                      </option>
                      <option value="OFFERED">OFFERED</option>
                      <option value="ACCEPTED">ACCEPTED</option>
                      <option value="PARTNER_TO_PICKUP">
                        PARTNER_TO_PICKUP
                      </option>
                      <option value="ITEM_COLLECTED">ITEM_COLLECTED</option>
                      <option value="IN_TRANSIT">IN_TRANSIT</option>
                      <option value="DELIVERED">DELIVERED</option>
                      <option value="RETURNED_TO_ORIGIN">
                        RETURNED_TO_ORIGIN
                      </option>
                      <option value="FAILED">FAILED</option>
                    </select>
                  }
                  columns={[
                    {
                      key: "job_code",
                      header: "Job / Leg",
                      sortValue: (j) => j.job_code,
                      render: (j) => (
                        <div>
                          <span className="font-mono font-bold text-[#242424]">
                            {j.job_code}
                          </span>
                          <p className="text-[11px] text-[#737373]">
                            {j.leg_type} • {j.rental_code}
                          </p>
                        </div>
                      ),
                    },
                    {
                      key: "area",
                      header: "City & Partner",
                      render: (j) => (
                        <div>
                          <span className="font-medium text-[#242424]">
                            {j.city}
                          </span>
                          <p className="text-[11px] text-[#737373]">
                            {j.assigned_partner?.display_name ?? "Unassigned"}
                          </p>
                        </div>
                      ),
                    },
                    {
                      key: "fee",
                      header: "Fee",
                      align: "right",
                      sortValue: (j) => j.delivery_fee_paise,
                      render: (j) => (
                        <span className="font-bold text-[#242424]">
                          ₹{(j.delivery_fee_paise / 100).toFixed(0)}
                        </span>
                      ),
                    },
                    {
                      key: "status",
                      header: "Status",
                      sortValue: (j) => j.status,
                      render: (j) => (
                        <Badge
                          tone={
                            j.status === "DELIVERED" ||
                            j.status === "RETURNED_TO_ORIGIN"
                              ? "success"
                              : j.status === "FAILED"
                                ? "danger"
                                : "accent"
                          }
                        >
                          {j.status}
                        </Badge>
                      ),
                    },
                    {
                      key: "actions",
                      header: "Inspect",
                      align: "right",
                      render: (j) => (
                        <Button
                          size="sm"
                          variant={
                            selectedJob?.id === j.id ? "primary" : "outline"
                          }
                          onClick={() => setSelectedJobId(j.id)}
                        >
                          Manage
                        </Button>
                      ),
                    },
                  ]}
                />

                {selectedJob && (
                  <Card
                    title={`Job Inspector: ${selectedJob.job_code} (${selectedJob.leg_type})`}
                    subtitle={`Rental ${selectedJob.rental_code} • ${selectedJob.city}`}
                    headerExtra={
                      <Badge tone="accent">{selectedJob.status}</Badge>
                    }
                  >
                    <p className="text-xs text-[#242424]">
                      <strong>Route:</strong> {selectedJob.origin_address} →{" "}
                      {selectedJob.destination_address}
                    </p>

                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void client
                            .getJobHandovers(selectedJob.id)
                            .then((res) =>
                              setJobHandovers((prev) => ({
                                ...prev,
                                [selectedJob.id]: res,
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

                      {(selectedJob.status === "PENDING_ASSIGNMENT" ||
                        selectedJob.status === "OFFERED" ||
                        selectedJob.status === "FAILED") && (
                        <>
                          <select
                            value={
                              assignPartnerIds[selectedJob.id] ??
                              approvedPartners[0]?.id ??
                              ""
                            }
                            onChange={(e) =>
                              setAssignPartnerIds((prev) => ({
                                ...prev,
                                [selectedJob.id]: e.target.value,
                              }))
                            }
                            className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs text-[#242424]"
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
                            onClick={() => void handleAssignJob(selectedJob.id)}
                          >
                            Offer / Assign
                          </Button>
                          {(selectedJob.status === "OFFERED" ||
                            selectedJob.status === "FAILED") && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                void handleReleaseJob(selectedJob.id)
                              }
                            >
                              Reset to Pool
                            </Button>
                          )}
                        </>
                      )}
                    </div>

                    {(jobHandovers[selectedJob.id] ?? []).length > 0 && (
                      <div className="mt-3 space-y-1.5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
                        {jobHandovers[selectedJob.id].map((h) => (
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
                  </Card>
                )}
              </div>
            )}

            {tab === "CATEGORIES" && (
              <div className="space-y-5">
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

                <DataTable
                  rows={categories}
                  getRowKey={(c) => c.id}
                  pageSize={12}
                  emptyTitle="No Categories Found"
                  emptyDescription="Create a top-level marketplace category above."
                  columns={[
                    {
                      key: "name",
                      header: "Category",
                      sortValue: (c) => c.name,
                      render: (c) => (
                        <div className="flex items-center gap-2.5">
                          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#FFF1BD] text-[#242424]">
                            <CategoryIcon name={c.icon_name} size={14} />
                          </span>
                          <div>
                            <p className="font-bold text-[#242424]">{c.name}</p>
                            <p className="font-mono text-[11px] text-[#737373]">
                              {c.slug}
                            </p>
                          </div>
                        </div>
                      ),
                    },
                    {
                      key: "subcategories",
                      header: "Subcategories",
                      render: (c) => (
                        <div className="flex flex-wrap gap-1">
                          {c.subcategories.slice(0, 4).map((sub) => (
                            <Badge key={sub.id} tone="neutral">
                              {sub.name}
                            </Badge>
                          ))}
                          {c.subcategories.length > 4 && (
                            <span className="text-[11px] text-[#737373]">
                              +{c.subcategories.length - 4} more
                            </span>
                          )}
                        </div>
                      ),
                    },
                    {
                      key: "items",
                      header: "Items",
                      align: "right",
                      sortValue: (c) => c.item_count,
                      render: (c) => (
                        <span className="font-bold">{c.item_count}</span>
                      ),
                    },
                    {
                      key: "status",
                      header: "Status",
                      sortValue: (c) => (c.is_active ? "ACTIVE" : "DISABLED"),
                      render: (c) => (
                        <Badge tone={c.is_active ? "success" : "neutral"}>
                          {c.is_active ? "ACTIVE" : "DISABLED"}
                        </Badge>
                      ),
                    },
                    {
                      key: "action",
                      header: "Action",
                      align: "right",
                      render: (c) => (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleToggleCategory(c)}
                        >
                          {c.is_active ? "Disable" : "Enable"}
                        </Button>
                      ),
                    },
                  ]}
                />
              </div>
            )}

            {tab === "CATALOG" && (
              <DataTable
                rows={filteredCatalog}
                getRowKey={(it) => it.id}
                searchValue={catalogSearch}
                onSearchChange={setCatalogSearch}
                searchPlaceholder="Filter listings by title, category, city, or owner..."
                emptyTitle="No Listings Match Filter"
                emptyDescription="Adjust search terms or publish listings from an Owner account."
                filterSlot={
                  <select
                    aria-label="Filter catalog status"
                    value={catalogStatusFilter}
                    onChange={(e) => setCatalogStatusFilter(e.target.value)}
                    className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-medium text-[#242424]"
                  >
                    <option value="">All Statuses</option>
                    <option value="ACTIVE">Active Only</option>
                    <option value="PAUSED">Paused Only</option>
                  </select>
                }
                columns={[
                  {
                    key: "title",
                    header: "Listing",
                    sortValue: (it) => it.title,
                    render: (it) => {
                      const img = it.media.find((m) => m.media_type === "IMAGE");
                      return (
                        <div className="flex items-center gap-3">
                          <div className="h-10 w-12 shrink-0 overflow-hidden rounded-lg bg-[#FFF9E8]">
                            {img ? (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img
                                src={client.resolveMediaUrl(img.media_url)}
                                alt={it.title}
                                className="h-full w-full object-cover"
                              />
                            ) : (
                              <div className="flex h-full w-full items-center justify-center text-[#737373]">
                                <CameraIcon size={14} />
                              </div>
                            )}
                          </div>
                          <div>
                            <p className="font-bold text-[#242424]">
                              {it.title}
                            </p>
                            <p className="text-[11px] text-[#737373]">
                              {it.neighborhood
                                ? `${it.neighborhood}, ${it.city}`
                                : it.city}
                            </p>
                          </div>
                        </div>
                      );
                    },
                  },
                  {
                    key: "category",
                    header: "Category",
                    sortValue: (it) => it.category,
                    render: (it) => (
                      <Badge tone="neutral">
                        {it.category}
                        {it.subcategory_name ? ` • ${it.subcategory_name}` : ""}
                      </Badge>
                    ),
                  },
                  {
                    key: "owner",
                    header: "Owner",
                    sortValue: (it) => it.owner.full_name,
                    render: (it) => (
                      <span className="text-[#242424]">
                        {it.owner.full_name}
                      </span>
                    ),
                  },
                  {
                    key: "rate",
                    header: "Daily / Deposit",
                    align: "right",
                    sortValue: (it) => it.daily_rate_paise,
                    render: (it) => (
                      <span className="font-semibold">
                        ₹{(it.daily_rate_paise / 100).toFixed(0)} / ₹
                        {(it.security_deposit_paise / 100).toFixed(0)}
                      </span>
                    ),
                  },
                  {
                    key: "status",
                    header: "Status",
                    sortValue: (it) => (it.is_active ? "ACTIVE" : "PAUSED"),
                    render: (it) => (
                      <Badge tone={it.is_active ? "success" : "danger"}>
                        {it.is_active ? "ACTIVE" : "PAUSED"}
                      </Badge>
                    ),
                  },
                  {
                    key: "moderation",
                    header: "Action",
                    align: "right",
                    render: (it) => (
                      <Button
                        size="sm"
                        variant={it.is_active ? "outline" : "primary"}
                        onClick={() => void handleModerateListing(it)}
                      >
                        {it.is_active ? "Pause" : "Restore"}
                      </Button>
                    ),
                  },
                ]}
              />
            )}

            {tab === "PRICING" && (
              <div className="space-y-5">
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
                          className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-sm"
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
                    <p className="text-2xl font-extrabold text-[#242424] tabular-nums">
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
              <div className="space-y-5">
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

                <DataTable
                  rows={filteredDisputes}
                  getRowKey={(d) => d.id}
                  searchValue={disputeSearch}
                  onSearchChange={setDisputeSearch}
                  searchPlaceholder="Search Dispute Code, Rental ID, or title..."
                  emptyTitle="No Matching Disputes"
                  emptyDescription="No rental disputes match the current filters."
                  filterSlot={
                    <div className="flex flex-wrap gap-2">
                      <select
                        aria-label="Filter dispute status"
                        value={disputeStatusFilter}
                        onChange={(e) => setDisputeStatusFilter(e.target.value)}
                        className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs text-[#242424]"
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
                        aria-label="Filter dispute category"
                        value={disputeCategoryFilter}
                        onChange={(e) =>
                          setDisputeCategoryFilter(e.target.value)
                        }
                        className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs text-[#242424]"
                      >
                        <option value="">All Categories</option>
                        <option value="ITEM_DAMAGED">ITEM_DAMAGED</option>
                        <option value="CONDITION_MISMATCH">
                          CONDITION_MISMATCH
                        </option>
                        <option value="MISSING_ACCESSORIES">
                          MISSING_ACCESSORIES
                        </option>
                        <option value="ITEM_NOT_RETURNED">
                          ITEM_NOT_RETURNED
                        </option>
                        <option value="LATE_RETURN">LATE_RETURN</option>
                        <option value="DELIVERY_DAMAGE">DELIVERY_DAMAGE</option>
                        <option value="DELIVERY_FAILURE">
                          DELIVERY_FAILURE
                        </option>
                        <option value="INCOMPLETE_HANDOVER">
                          INCOMPLETE_HANDOVER
                        </option>
                        <option value="OTHER">OTHER</option>
                      </select>
                    </div>
                  }
                  columns={[
                    {
                      key: "code",
                      header: "Dispute / Rental",
                      sortValue: (d) => d.dispute_code,
                      render: (d) => (
                        <div>
                          <span className="font-mono font-bold text-[#242424]">
                            {d.dispute_code}
                          </span>
                          <p className="text-[11px] text-[#737373]">
                            {d.rental_code}
                          </p>
                        </div>
                      ),
                    },
                    {
                      key: "title",
                      header: "Summary",
                      sortValue: (d) => d.title,
                      render: (d) => (
                        <span className="font-semibold text-[#242424]">
                          {d.title}
                        </span>
                      ),
                    },
                    {
                      key: "category",
                      header: "Category",
                      sortValue: (d) => d.category,
                      render: (d) => <Badge tone="neutral">{d.category}</Badge>,
                    },
                    {
                      key: "status",
                      header: "Status",
                      sortValue: (d) => d.status,
                      render: (d) => (
                        <Badge
                          tone={
                            d.status === "RESOLVED"
                              ? "success"
                              : d.status === "REJECTED" || d.status === "CLOSED"
                                ? "neutral"
                                : "accent"
                          }
                        >
                          {d.status}
                        </Badge>
                      ),
                    },
                    {
                      key: "inspect",
                      header: "Case",
                      align: "right",
                      render: (d) => (
                        <Button
                          size="sm"
                          variant={
                            selectedDispute?.id === d.id ? "primary" : "outline"
                          }
                          onClick={() => setSelectedDisputeId(d.id)}
                        >
                          Inspect
                        </Button>
                      ),
                    },
                  ]}
                />

                {selectedDispute && (
                  <Card
                    title={`Dispute Case: ${selectedDispute.dispute_code} (${selectedDispute.rental_code})`}
                    subtitle={selectedDispute.title}
                    headerExtra={
                      <Badge tone="accent">{selectedDispute.status}</Badge>
                    }
                  >
                    <p className="text-xs leading-relaxed text-[#737373]">
                      {selectedDispute.description}
                    </p>
                    {selectedDispute.internal_admin_notes && (
                      <div className="mt-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
                        <strong>Admin-Only Internal Notes:</strong>{" "}
                        {selectedDispute.internal_admin_notes}
                      </div>
                    )}

                    <div className="mt-3">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void client
                            .getRentalEvidenceCheckpoints(
                              selectedDispute.rental_id,
                            )
                            .then((cps) =>
                              setDisputeEvidenceMap((prev) => ({
                                ...prev,
                                [selectedDispute.rental_id]: cps,
                              })),
                            )
                        }
                      >
                        Inspect Rental Condition Evidence
                      </Button>
                    </div>

                    {(disputeEvidenceMap[selectedDispute.rental_id] ?? [])
                      .length > 0 && (
                      <div className="mt-3 space-y-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs">
                        {disputeEvidenceMap[selectedDispute.rental_id].map(
                          (cp) => (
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
                                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white px-2.5 py-1.5"
                                  >
                                    <span>
                                      [{ev.submitter_role}] {ev.safe_filename} (
                                      {ev.upload_status})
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
                          ),
                        )}
                        {Object.entries(adminPreviewUrls).map(([evId, p]) => (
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
                        ))}
                      </div>
                    )}

                    <div className="mt-4 grid gap-3 sm:grid-cols-3">
                      <Input
                        label="Admin Internal Note (Hidden)"
                        value={internalNoteInputs[selectedDispute.id] ?? ""}
                        onChange={(e) =>
                          setInternalNoteInputs((prev) => ({
                            ...prev,
                            [selectedDispute.id]: e.target.value,
                          }))
                        }
                        placeholder="Internal investigation notes"
                      />
                      <Input
                        label="Additional Info Prompt"
                        value={infoPromptInputs[selectedDispute.id] ?? ""}
                        onChange={(e) =>
                          setInfoPromptInputs((prev) => ({
                            ...prev,
                            [selectedDispute.id]: e.target.value,
                          }))
                        }
                        placeholder="Ask owner/renter for info"
                      />
                      <Input
                        label="Resolution Decision Summary"
                        value={resolutionInputs[selectedDispute.id] ?? ""}
                        onChange={(e) =>
                          setResolutionInputs((prev) => ({
                            ...prev,
                            [selectedDispute.id]: e.target.value,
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
                            .updateAdminDispute(selectedDispute.id, {
                              status: "UNDER_REVIEW",
                              internal_admin_notes:
                                internalNoteInputs[selectedDispute.id] ||
                                undefined,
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
                            .updateAdminDispute(selectedDispute.id, {
                              status: "WAITING_FOR_INFORMATION",
                              additional_info_requested_from: "BOTH",
                              additional_info_prompt:
                                infoPromptInputs[selectedDispute.id] ||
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
                            .updateAdminDispute(selectedDispute.id, {
                              status: "RESOLVED",
                              resolution_summary:
                                resolutionInputs[selectedDispute.id] ||
                                "Dispute reviewed and resolved by Admin.",
                              internal_admin_notes:
                                internalNoteInputs[selectedDispute.id] ||
                                undefined,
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
                            .updateAdminDispute(selectedDispute.id, {
                              status: "REJECTED",
                              resolution_summary:
                                resolutionInputs[selectedDispute.id] ||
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
                            .updateAdminDispute(selectedDispute.id, {
                              status: "CLOSED",
                            })
                            .then(() => loadAdminData())
                        }
                      >
                        Close
                      </Button>
                    </div>
                  </Card>
                )}

                <Card
                  title="Review Moderation & Reported Content"
                  subtitle="Inspect flagged rental reviews and publish/hide/remove"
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
                            className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-bold text-[#242424]">
                                {rev.reviewer_name} ({rev.reviewer_role}) •{" "}
                                {rev.overall_rating}/5 ★ • Reports:{" "}
                                {reports.length}
                              </span>
                              <Badge tone="accent">
                                {rev.moderation_status}
                              </Badge>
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
              <div className="space-y-5">
                <DataTable
                  rows={filteredUsers}
                  getRowKey={(u) => u.id}
                  searchValue={userSearch}
                  onSearchChange={setUserSearch}
                  searchPlaceholder="Search user name or email..."
                  emptyTitle="No Accounts Match Filter"
                  emptyDescription="Clear the search query or role filter to view all registered accounts."
                  filterSlot={
                    <select
                      aria-label="Filter by user role"
                      value={userRoleFilter}
                      onChange={(e) => setUserRoleFilter(e.target.value)}
                      className="rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-medium text-[#242424]"
                    >
                      <option value="">All Roles</option>
                      <option value="OWNER">OWNER</option>
                      <option value="RENTER">RENTER</option>
                      <option value="DELIVERY_PARTNER">DELIVERY_PARTNER</option>
                      <option value="ADMIN">ADMIN</option>
                    </select>
                  }
                  columns={[
                    {
                      key: "name",
                      header: "Account",
                      sortValue: (u) => u.full_name || u.email,
                      render: (u) => (
                        <div>
                          <p className="font-bold text-[#242424]">
                            {u.full_name || u.email}
                          </p>
                          <p className="text-[11px] text-[#737373]">
                            {u.email}
                          </p>
                        </div>
                      ),
                    },
                    {
                      key: "roles",
                      header: "Roles",
                      render: (u) => (
                        <div className="flex flex-wrap gap-1">
                          {u.roles.map((r) => (
                            <Badge key={r} tone="primary">
                              {r}
                            </Badge>
                          ))}
                        </div>
                      ),
                    },
                    {
                      key: "partner_status",
                      header: "Partner KYC",
                      sortValue: (u) => u.delivery_approval_status ?? "",
                      render: (u) =>
                        u.delivery_approval_status ? (
                          <Badge
                            tone={
                              u.delivery_approval_status === "APPROVED"
                                ? "success"
                                : u.delivery_approval_status === "PENDING"
                                  ? "accent"
                                  : "danger"
                            }
                          >
                            {u.delivery_approval_status}
                          </Badge>
                        ) : (
                          <span className="text-[#737373]">—</span>
                        ),
                    },
                    {
                      key: "action",
                      header: "Controls",
                      align: "right",
                      render: (u) => (
                        <div className="flex flex-wrap justify-end gap-1.5">
                          {u.roles.includes("DELIVERY_PARTNER") && (
                            <Button
                              size="sm"
                              variant={
                                selectedPartnerUser?.id === u.id
                                  ? "primary"
                                  : "outline"
                              }
                              onClick={() => setSelectedUserId(u.id)}
                            >
                              Review Partner
                            </Button>
                          )}
                          {!u.roles.includes("ADMIN") && (
                            <Button
                              size="sm"
                              variant={u.is_active ? "danger" : "outline"}
                              onClick={() =>
                                void client
                                  .suspendAdminUser(
                                    u.id,
                                    u.is_active,
                                    u.is_active
                                      ? "Suspended by Trust Admin"
                                      : "Reinstated by Trust Admin",
                                  )
                                  .then(() => {
                                    setNotice("Account status updated.");
                                    return loadAdminData();
                                  })
                                  .catch((e) =>
                                    setError(e instanceof Error ? e.message : "Failed"),
                                  )
                              }
                            >
                              {u.is_active ? "Suspend" : "Reinstate"}
                            </Button>
                          )}
                        </div>
                      ),
                    },
                  ]}
                />

                {selectedPartnerUser &&
                  selectedPartnerUser.roles.includes("DELIVERY_PARTNER") && (
                    <Card
                      title={`Delivery Partner Controls: ${
                        selectedPartnerUser.full_name ||
                        selectedPartnerUser.email
                      }`}
                      subtitle={selectedPartnerUser.email}
                      headerExtra={
                        <Badge
                          tone={
                            selectedPartnerUser.delivery_approval_status ===
                            "APPROVED"
                              ? "success"
                              : "accent"
                          }
                        >
                          {selectedPartnerUser.delivery_approval_status ??
                            "PENDING"}
                        </Badge>
                      }
                    >
                      {selectedPartnerUser.delivery_partner_profile && (
                        <div className="mb-4 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
                          <strong>Vehicle:</strong>{" "}
                          {
                            selectedPartnerUser.delivery_partner_profile
                              .vehicle_type
                          }
                          {selectedPartnerUser.delivery_partner_profile
                            .vehicle_details
                            ? ` (${selectedPartnerUser.delivery_partner_profile.vehicle_details})`
                            : ""}{" "}
                          • <strong>Service Area:</strong>{" "}
                          {
                            selectedPartnerUser.delivery_partner_profile
                              .service_area
                          }{" "}
                          • <strong>Available:</strong>{" "}
                          {selectedPartnerUser.delivery_partner_profile
                            .is_available
                            ? "YES"
                            : "NO"}
                        </div>
                      )}
                      <div className="flex flex-wrap items-end gap-2">
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() =>
                            void updatePartnerStatus(
                              selectedPartnerUser.id,
                              "APPROVED",
                            )
                          }
                        >
                          Approve / Reactivate
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            void updatePartnerStatus(
                              selectedPartnerUser.id,
                              "SUSPENDED",
                            )
                          }
                        >
                          Suspend
                        </Button>
                        <div className="min-w-[200px] flex-1">
                          <Input
                            label="Rejection Reason"
                            value={rejectReasons[selectedPartnerUser.id] ?? ""}
                            onChange={(e) =>
                              setRejectReasons((prev) => ({
                                ...prev,
                                [selectedPartnerUser.id]: e.target.value,
                              }))
                            }
                            placeholder="Reason if rejecting"
                          />
                        </div>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            void updatePartnerStatus(
                              selectedPartnerUser.id,
                              "REJECTED",
                            )
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    </Card>
                  )}
              </div>
            )}

            {tab === "VERIFICATIONS" && <AdminTrustSecurityPanel mode="VERIFICATIONS" />}
            {tab === "CHAT_REPORTS" && <AdminTrustSecurityPanel mode="CHAT_REPORTS" />}
            {tab === "SECURITY_OBS" && <AdminTrustSecurityPanel mode="SECURITY_OBS" />}
          </>
        )}
      </div>
    </div>
  );
}
