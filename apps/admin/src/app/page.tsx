"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  ProtectedAuthShell,
  useAuth,
} from "@anytime/design-system";
import type {
  AdminOverview,
  AdminUserSummary,
  DeliveryApprovalStatus,
  MembershipPlan,
} from "@anytime/shared-types";

type AdminTab = "OVERVIEW" | "PLANS" | "USERS";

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
  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewRes, plansRes, usersRes] = await Promise.all([
        client.getAdminOverview(),
        client.getAdminPlans(),
        client.getAdminUsers(),
      ]);
      setOverview(overviewRes);
      setPlans(plansRes);
      setUsers(usersRes);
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
      await client.updatePartnerApproval(userId, status);
      setNotice(`Updated delivery partner status to ${status}.`);
      await loadAdminData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update partner.",
      );
    }
  }

  return (
    <div className="space-y-6">
      <nav className="flex flex-wrap gap-2 border-b border-[#DCE1E5] pb-4">
        <Button
          variant={tab === "OVERVIEW" ? "primary" : "outline"}
          onClick={() => setTab("OVERVIEW")}
        >
          Overview
        </Button>
        <Button
          variant={tab === "PLANS" ? "primary" : "outline"}
          onClick={() => setTab("PLANS")}
        >
          Membership Plans
        </Button>
        <Button
          variant={tab === "USERS" ? "primary" : "outline"}
          onClick={() => setTab("USERS")}
        >
          Users & Partners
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
                  <div className="flex flex-wrap items-center justify-between gap-3">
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
                    {u.roles.includes("DELIVERY_PARTNER") && (
                      <div className="flex gap-2">
                        <Button
                          variant="primary"
                          onClick={() =>
                            void updatePartnerStatus(u.id, "APPROVED")
                          }
                        >
                          Approve
                        </Button>
                        <Button
                          variant="outline"
                          onClick={() =>
                            void updatePartnerStatus(u.id, "SUSPENDED")
                          }
                        >
                          Suspend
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
