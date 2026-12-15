"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Input,
  ProtectedAuthShell,
  useAuth,
} from "@anytime/design-system";
import type {
  AdminDeliveryMetrics,
  AdminOverview,
  AdminUserSummary,
  DeliveryApprovalStatus,
  DeliveryComplaint,
  DeliveryJob,
  DeliveryPricingConfig,
  HandoverVerificationSummary,
  MembershipPlan,
} from "@anytime/shared-types";

type AdminTab = "OVERVIEW" | "PLANS" | "USERS" | "DELIVERY_OPS" | "PRICING";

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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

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
      ] = await Promise.all([
        client.getAdminOverview(),
        client.getAdminDeliveryMetrics(),
        client.getAdminPlans(),
        client.getAdminUsers(),
        client.getAdminDeliveryJobs(),
        client.getAdminDeliveryPricing(),
        client.getAdminDeliveryComplaints(),
      ]);
      setOverview(overviewRes);
      setDeliveryMetrics(metricsRes);
      setPlans(plansRes);
      setUsers(usersRes);
      setDeliveryJobs(jobsRes);
      setPricingRules(pricingRes);
      setComplaints(complaintsRes);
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
  }, [client]);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  const approvedPartners = users.filter(
    (u) =>
      u.roles.includes("DELIVERY_PARTNER") &&
      u.delivery_approval_status === "APPROVED",
  );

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
        status === "REJECTED" ? rejectReasons[userId] || "Did not meet criteria" : undefined,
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

  return (
    <div className="space-y-6">
      <nav className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE1E5] pb-4">
        <div className="flex flex-wrap gap-2">
          <Button
            variant={tab === "OVERVIEW" ? "primary" : "outline"}
            onClick={() => setTab("OVERVIEW")}
          >
            Overview
          </Button>
          <Button
            variant={tab === "DELIVERY_OPS" ? "primary" : "outline"}
            onClick={() => setTab("DELIVERY_OPS")}
          >
            Delivery Jobs ({deliveryJobs.length})
          </Button>
          <Button
            variant={tab === "PRICING" ? "primary" : "outline"}
            onClick={() => setTab("PRICING")}
          >
            Delivery Pricing & Complaints
          </Button>
          <Button
            variant={tab === "USERS" ? "primary" : "outline"}
            onClick={() => setTab("USERS")}
          >
            Users & Partners
          </Button>
          <Button
            variant={tab === "PLANS" ? "primary" : "outline"}
            onClick={() => setTab("PLANS")}
          >
            Membership Plans
          </Button>
        </div>
        <Button variant="outline" onClick={() => void loadAdminData()}>
          Refresh
        </Button>
      </nav>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <Card title="Loading Admin Data">
          <p className="text-sm text-[#5C6873]">Fetching platform state...</p>
        </Card>
      ) : (
        <>
          {tab === "OVERVIEW" && overview && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <Card title="Users">
                  <p className="text-2xl font-bold text-[#172B40]">
                    {overview.total_users}
                  </p>
                </Card>
                <Card title="Active Sessions">
                  <p className="text-2xl font-bold text-[#172B40]">
                    {overview.active_sessions}
                  </p>
                </Card>
                <Card title="Active Plans">
                  <p className="text-2xl font-bold text-[#172B40]">
                    {overview.active_memberships}
                  </p>
                </Card>
                <Card title="Pending Partners">
                  <p className="text-2xl font-bold text-[#D99A36]">
                    {overview.pending_delivery_partners}
                  </p>
                </Card>
                <Card title="Configured Plans">
                  <p className="text-2xl font-bold text-[#172B40]">
                    {overview.configured_plans}
                  </p>
                </Card>
              </div>

              {deliveryMetrics && (
                <Card title="Delivery Operations Metrics">
                  <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6 text-sm">
                    <div>
                      <p className="text-[#5C6873]">Approved Partners</p>
                      <p className="text-lg font-bold text-[#1E7E4E]">
                        {deliveryMetrics.approved_partners}
                      </p>
                    </div>
                    <div>
                      <p className="text-[#5C6873]">Total Jobs</p>
                      <p className="text-lg font-bold text-[#172B40]">
                        {deliveryMetrics.total_jobs}
                      </p>
                    </div>
                    <div>
                      <p className="text-[#5C6873]">Active Transit</p>
                      <p className="text-lg font-bold text-[#D99A36]">
                        {deliveryMetrics.active_jobs}
                      </p>
                    </div>
                    <div>
                      <p className="text-[#5C6873]">Completed</p>
                      <p className="text-lg font-bold text-[#1E7E4E]">
                        {deliveryMetrics.completed_jobs}
                      </p>
                    </div>
                    <div>
                      <p className="text-[#5C6873]">Failed / Complaints</p>
                      <p className="text-lg font-bold text-[#B9382C]">
                        {deliveryMetrics.failed_jobs} /{" "}
                        {deliveryMetrics.open_complaints}
                      </p>
                    </div>
                    <div>
                      <p className="text-[#5C6873]">Recorded Fees</p>
                      <p className="text-lg font-bold text-[#172B40]">
                        ₹
                        {(
                          deliveryMetrics.recorded_completed_fees_paise / 100
                        ).toFixed(0)}
                      </p>
                    </div>
                  </div>
                </Card>
              )}
            </div>
          )}

          {tab === "DELIVERY_OPS" && (
            <div className="space-y-4">
              {deliveryJobs.length === 0 ? (
                <Card title="No Delivery Jobs">
                  <p className="text-sm text-[#5C6873]">
                    No rentals have selected optional DELIVERY legs yet.
                  </p>
                </Card>
              ) : (
                deliveryJobs.map((job) => (
                  <Card
                    key={job.id}
                    title={`${job.job_code} • ${job.leg_type} (${job.rental_code})`}
                    subtitle={`${job.city} • Fee: ₹${(
                      job.delivery_fee_paise / 100
                    ).toFixed(0)}`}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge
                        tone={
                          job.status === "DELIVERED" ||
                          job.status === "RETURNED_TO_ORIGIN"
                            ? "success"
                            : job.status === "FAILED"
                              ? "neutral"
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
                    <p className="mt-2 text-xs text-[#34495E]">
                      Route: {job.origin_address} → {job.destination_address}
                    </p>
                    <div className="mt-2">
                      <Button
                        variant="outline"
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
                        <div className="mt-2 space-y-1 rounded bg-[#F2F4F5] p-2 text-xs text-[#34495E]">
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
                      <div className="mt-3 flex flex-wrap items-center gap-2">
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
                          className="rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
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
                          onClick={() => void handleAssignJob(job.id)}
                        >
                          Offer / Assign
                        </Button>
                        {(job.status === "OFFERED" ||
                          job.status === "FAILED") && (
                          <Button
                            variant="outline"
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
                    <div className="mt-3 flex items-center justify-between">
                      <Badge tone={rule.is_active ? "success" : "neutral"}>
                        {rule.is_active ? "ACTIVE" : "INACTIVE"}
                      </Badge>
                      <Button
                        variant="primary"
                        onClick={() => void handleSavePricing(rule)}
                      >
                        Save Pricing
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>

              <Card title="Delivery Complaints">
                {complaints.length === 0 ? (
                  <p className="text-sm text-[#5C6873]">
                    No delivery complaints reported.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {complaints.map((c) => (
                      <div
                        key={c.id}
                        className="rounded border border-[#DCE1E5] p-3 text-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#172B40]">
                            {c.reason_code}
                          </span>
                          <Badge tone="accent">{c.status}</Badge>
                        </div>
                        <p className="mt-1 text-[#252B32]">{c.description}</p>
                        {c.status !== "RESOLVED" && c.status !== "DISMISSED" && (
                          <div className="mt-2 flex gap-2">
                            <Button
                              variant="primary"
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
            <div className="grid gap-4 md:grid-cols-2">
              {plans.map((plan) => (
                <Card
                  key={plan.id}
                  title={`${plan.name} (${plan.code})`}
                  subtitle={`${plan.role_scope} • ${plan.tier}`}
                >
                  <p className="text-lg font-semibold text-[#172B40]">
                    ₹{(plan.monthly_price_paise / 100).toFixed(0)} /{" "}
                    {plan.billing_interval_days}d
                  </p>
                  <div className="mt-3 flex items-center justify-between">
                    <Badge tone={plan.is_active ? "success" : "neutral"}>
                      {plan.is_active ? "ACTIVE" : "INACTIVE"}
                    </Badge>
                    <Button
                      variant="outline"
                      onClick={() => void togglePlanActive(plan)}
                    >
                      {plan.is_active ? "Disable" : "Enable"}
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          )}

          {tab === "USERS" && (
            <div className="space-y-3">
              {users.map((u) => (
                <Card key={u.id} title={u.full_name || u.email} subtitle={u.email}>
                  <div className="space-y-3">
                    <div className="flex flex-wrap gap-2">
                      {u.roles.map((r) => (
                        <Badge key={r} tone="primary">
                          {r}
                        </Badge>
                      ))}
                      {u.delivery_approval_status && (
                        <Badge tone="accent">
                          PARTNER: {u.delivery_approval_status}
                        </Badge>
                      )}
                    </div>
                    {u.delivery_partner_profile && (
                      <div className="rounded bg-[#F2F4F5] p-3 text-xs text-[#34495E]">
                        Vehicle: {u.delivery_partner_profile.vehicle_type}
                        {u.delivery_partner_profile.vehicle_details
                          ? ` (${u.delivery_partner_profile.vehicle_details})`
                          : ""}{" "}
                        • Area: {u.delivery_partner_profile.service_area} •
                        Available:{" "}
                        {u.delivery_partner_profile.is_available ? "YES" : "NO"}
                      </div>
                    )}
                    {u.roles.includes("DELIVERY_PARTNER") && (
                      <div className="flex flex-wrap items-end gap-2">
                        <Button
                          variant="primary"
                          onClick={() =>
                            void updatePartnerStatus(u.id, "APPROVED")
                          }
                        >
                          Approve / Reactivate
                        </Button>
                        <Button
                          variant="outline"
                          onClick={() =>
                            void updatePartnerStatus(u.id, "SUSPENDED")
                          }
                        >
                          Suspend
                        </Button>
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
                        <Button
                          variant="outline"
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
        </>
      )}
    </div>
  );
}
