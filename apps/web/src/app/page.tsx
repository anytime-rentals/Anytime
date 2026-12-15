"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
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
  MembershipPlan,
  MyMembershipsResponse,
} from "@anytime/shared-types";

type WebTab = "WORKSPACE" | "PROFILE" | "MEMBERSHIPS";

export default function WebWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Owner & Renter"
      roleLabel="M1 Identity"
      allowedRoles={["OWNER", "RENTER"]}
      allowRegistration
      registrationType="STANDARD"
      allowRoleSwitch
    >
      <WebDashboard />
    </ProtectedAuthShell>
  );
}

function WebDashboard() {
  const { user, client, updateProfile, switchRole } = useAuth();
  const [tab, setTab] = useState<WebTab>("WORKSPACE");

  const [fullName, setFullName] = useState(user?.profile.full_name ?? "");
  const [city, setCity] = useState(user?.profile.city ?? "");
  const [neighborhood, setNeighborhood] = useState(
    user?.profile.neighborhood ?? "",
  );
  const [bio, setBio] = useState(user?.profile.bio ?? "");
  const [profileNotice, setProfileNotice] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [memberships, setMemberships] = useState<MyMembershipsResponse | null>(
    null,
  );
  const [membershipLoading, setMembershipLoading] = useState(false);
  const [membershipNotice, setMembershipNotice] = useState<string | null>(null);
  const [membershipError, setMembershipError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setFullName(user.profile.full_name);
    setCity(user.profile.city ?? "");
    setNeighborhood(user.profile.neighborhood ?? "");
    setBio(user.profile.bio ?? "");
  }, [user]);

  const loadMembershipData = useCallback(async () => {
    setMembershipLoading(true);
    setMembershipError(null);
    try {
      const [allPlans, mySubs] = await Promise.all([
        client.getMembershipPlans(),
        client.getMyMemberships(),
      ]);
      setPlans(allPlans);
      setMemberships(mySubs);
    } catch (err) {
      setMembershipError(
        err instanceof Error ? err.message : "Failed to load memberships.",
      );
    } finally {
      setMembershipLoading(false);
    }
  }, [client]);

  useEffect(() => {
    if (tab === "MEMBERSHIPS") {
      void loadMembershipData();
    }
  }, [tab, loadMembershipData]);

  if (!user) return null;

  const isOwnerMode = user.active_role === "OWNER";

  async function handleSaveProfile(event: FormEvent) {
    event.preventDefault();
    setSavingProfile(true);
    setProfileNotice(null);
    setProfileError(null);
    try {
      await updateProfile({
        full_name: fullName,
        city: city || undefined,
        neighborhood: neighborhood || undefined,
        bio: bio || undefined,
      });
      setProfileNotice("Shared profile updated.");
    } catch (err) {
      setProfileError(
        err instanceof Error ? err.message : "Failed to update profile.",
      );
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleSubscribe(planId: string) {
    setMembershipNotice(null);
    setMembershipError(null);
    try {
      const activated = await client.subscribePlan(planId);
      setMembershipNotice(
        `Activated ${activated.plan.name} (${activated.role_scope}).`,
      );
      await loadMembershipData();
    } catch (err) {
      setMembershipError(
        err instanceof Error ? err.message : "Failed to activate plan.",
      );
    }
  }

  return (
    <div className="space-y-6">
      <nav className="flex flex-wrap items-center gap-2 border-b border-[#DCE1E5] pb-4">
        <Button
          variant={tab === "WORKSPACE" ? "primary" : "outline"}
          onClick={() => setTab("WORKSPACE")}
        >
          {isOwnerMode ? "Owner Workspace" : "Renter Workspace"}
        </Button>
        <Button
          variant={tab === "PROFILE" ? "primary" : "outline"}
          onClick={() => setTab("PROFILE")}
        >
          Account Profile
        </Button>
        <Button
          variant={tab === "MEMBERSHIPS" ? "primary" : "outline"}
          onClick={() => setTab("MEMBERSHIPS")}
        >
          Membership Plans
        </Button>
      </nav>

      {tab === "WORKSPACE" && (
        <div className="grid gap-6 md:grid-cols-2">
          <Card
            title={isOwnerMode ? "Owner Mode Active" : "Renter Mode Active"}
            subtitle={`Unified account: ${user.email}`}
          >
            <p className="text-sm leading-relaxed text-[#252B32]">
              {isOwnerMode
                ? "You are operating in Owner mode. In M2–M3, you will list rental-only items, set rates, negotiate terms, and verify handover/return OTPs."
                : "You are operating in Renter mode. In M2–M3, you will discover nearby items, choose independent pickup/return preferences, and carry your Rental Pass."}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {user.roles.map((r) => (
                <Badge
                  key={r}
                  tone={r === user.active_role ? "accent" : "neutral"}
                >
                  {r}
                </Badge>
              ))}
            </div>
            <div className="mt-5">
              <Button
                variant="outline"
                onClick={() =>
                  void switchRole(isOwnerMode ? "RENTER" : "OWNER")
                }
              >
                Switch to {isOwnerMode ? "Renter" : "Owner"} Role
              </Button>
            </div>
          </Card>

          <Card
            title="Account & Fulfillment Invariants"
            subtitle="Verified single-account identity"
          >
            <ul className="space-y-2 text-sm text-[#34495E]">
              <li>Account ID: {user.id}</li>
              <li>Full Name: {user.profile.full_name}</li>
              <li>City: {user.profile.city ?? "Not set"}</li>
              <li>Self-pickup & self-return remain permanently available</li>
            </ul>
          </Card>
        </div>
      )}

      {tab === "PROFILE" && (
        <Card
          title="Shared Account Profile"
          subtitle="Updates apply across both Owner and Renter modes"
        >
          {profileNotice && (
            <Alert tone="success" className="mb-4">
              {profileNotice}
            </Alert>
          )}
          {profileError && (
            <Alert tone="error" className="mb-4">
              {profileError}
            </Alert>
          )}
          <form onSubmit={handleSaveProfile} className="grid gap-4 md:grid-cols-2">
            <Input
              label="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <Input
              label="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
            <Input
              label="Neighborhood"
              value={neighborhood}
              onChange={(e) => setNeighborhood(e.target.value)}
            />
            <Input
              label="Bio"
              value={bio}
              onChange={(e) => setBio(e.target.value)}
            />
            <div className="md:col-span-2">
              <Button type="submit" variant="primary" disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Save Profile"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {tab === "MEMBERSHIPS" && (
        <div className="space-y-4">
          {membershipNotice && <Alert tone="success">{membershipNotice}</Alert>}
          {membershipError && <Alert tone="error">{membershipError}</Alert>}
          {membershipLoading ? (
            <Card title="Loading membership plans">
              <p className="text-sm text-[#5C6873]">
                Fetching configurable plans and entitlements...
              </p>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-3">
              {plans.map((plan) => {
                const activeEntitlement =
                  memberships?.entitlements_by_scope[plan.role_scope];
                const isCurrent =
                  activeEntitlement?.plan_code === plan.code &&
                  activeEntitlement?.status === "ACTIVE";
                return (
                  <Card
                    key={plan.id}
                    title={plan.name}
                    subtitle={`${plan.role_scope} • ${plan.tier}`}
                  >
                    <p className="text-xl font-bold text-[#172B40]">
                      ₹{(plan.monthly_price_paise / 100).toFixed(0)}
                      <span className="text-xs font-normal text-[#5C6873]">
                        {" "}
                        / {plan.billing_interval_days} days
                      </span>
                    </p>
                    <p className="mt-2 text-sm text-[#34495E]">
                      {plan.description}
                    </p>
                    <div className="mt-4">
                      {isCurrent ? (
                        <Badge tone="success">Active Plan</Badge>
                      ) : (
                        <Button
                          variant="accent"
                          onClick={() => void handleSubscribe(plan.id)}
                        >
                          Select Plan
                        </Button>
                      )}
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
