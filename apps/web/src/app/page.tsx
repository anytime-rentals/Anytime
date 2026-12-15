"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  Alert,
  Badge,
  Button,
  CalendarIcon,
  Card,
  CheckCircleIcon,
  Input,
  MessageSquareIcon,
  PackageIcon,
  ProtectedAuthShell,
  SearchIcon,
  ShieldCheckIcon,
  StatCard,
  UserIcon,
  useAuth,
} from "@anytime/design-system";
import type { MembershipPlan, UserMembership } from "@anytime/shared-types";
import { DiscoveryPanel } from "../components/DiscoveryPanel";
import { NegotiationsPanel } from "../components/NegotiationsPanel";
import { OwnerListingsPanel } from "../components/OwnerListingsPanel";
import { RentalsPanel } from "../components/RentalsPanel";

type WebTab =
  | "DISCOVERY"
  | "MY_LISTINGS"
  | "NEGOTIATIONS"
  | "RENTALS"
  | "PROFILE"
  | "MEMBERSHIPS";

export default function WebWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Owner & Renter Marketplace"
      roleLabel="Unified Account"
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
  const { user, client, updateProfile } = useAuth();
  const [tab, setTab] = useState<WebTab>(
    user?.active_role === "OWNER" ? "MY_LISTINGS" : "DISCOVERY",
  );
  const [focusedRentalId, setFocusedRentalId] = useState<string | null>(null);
  const [fullName, setFullName] = useState(user?.profile.full_name ?? "");
  const [city, setCity] = useState(user?.profile.city ?? "");
  const [neighborhood, setNeighborhood] = useState(
    user?.profile.neighborhood ?? "",
  );
  const [bio, setBio] = useState(user?.profile.bio ?? "");
  const [profileNotice, setProfileNotice] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);

  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [memberships, setMemberships] = useState<UserMembership[]>([]);
  const [membershipNotice, setMembershipNotice] = useState<string | null>(null);
  const [membershipError, setMembershipError] = useState<string | null>(null);
  const [loadingMemberships, setLoadingMemberships] = useState(true);

  useEffect(() => {
    setFullName(user?.profile.full_name ?? "");
    setCity(user?.profile.city ?? "");
    setNeighborhood(user?.profile.neighborhood ?? "");
    setBio(user?.profile.bio ?? "");
  }, [user]);

  const loadMembershipData = useCallback(async () => {
    setLoadingMemberships(true);
    try {
      const [planList, myRes] = await Promise.all([
        client.getMembershipPlans(),
        client.getMyMemberships(),
      ]);
      setPlans(planList);
      setMemberships(myRes.subscriptions);
    } catch (err) {
      setMembershipError(
        err instanceof Error ? err.message : "Failed to load memberships.",
      );
    } finally {
      setLoadingMemberships(false);
    }
  }, [client]);

  useEffect(() => {
    void loadMembershipData();
  }, [loadMembershipData]);

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    setProfileNotice(null);
    setProfileError(null);
    try {
      await updateProfile({
        full_name: fullName,
        city: city || undefined,
        neighborhood: neighborhood || undefined,
        bio: bio || undefined,
      });
      setProfileNotice("Shared account profile updated across Owner & Renter.");
    } catch (err) {
      setProfileError(
        err instanceof Error ? err.message : "Could not save profile.",
      );
    }
  }

  async function handleSubscribe(planId: string) {
    setMembershipNotice(null);
    setMembershipError(null);
    try {
      await client.subscribePlan(planId);
      setMembershipNotice("Membership activated for your unified account.");
      await loadMembershipData();
    } catch (err) {
      setMembershipError(
        err instanceof Error ? err.message : "Could not subscribe to plan.",
      );
    }
  }

  async function handleCancelMembership(membershipId: string) {
    setMembershipNotice(null);
    setMembershipError(null);
    try {
      await client.cancelMembership(membershipId);
      setMembershipNotice("Membership cancelled.");
      await loadMembershipData();
    } catch (err) {
      setMembershipError(
        err instanceof Error ? err.message : "Could not cancel membership.",
      );
    }
  }

  if (!user) return null;

  const isOwnerActive = user.active_role === "OWNER";

  const navItems: Array<{
    key: WebTab;
    label: string;
    icon: ReactNode;
  }> = [
    {
      key: "DISCOVERY",
      label: "Explore Rentals",
      icon: <SearchIcon size={15} />,
    },
    ...(isOwnerActive
      ? [
          {
            key: "MY_LISTINGS" as WebTab,
            label: "My Listings",
            icon: <PackageIcon size={15} />,
          },
        ]
      : []),
    {
      key: "NEGOTIATIONS",
      label: "Negotiations",
      icon: <MessageSquareIcon size={15} />,
    },
    {
      key: "RENTALS",
      label: "Rentals & Handovers",
      icon: <CalendarIcon size={15} />,
    },
    {
      key: "MEMBERSHIPS",
      label: "Plans",
      icon: <ShieldCheckIcon size={15} />,
    },
    {
      key: "PROFILE",
      label: "Account",
      icon: <UserIcon size={15} />,
    },
  ];

  const activeOwnerPlan = memberships.find(
    (m) => m.status === "ACTIVE" && m.plan.role_scope === "OWNER",
  );
  const activeRenterPlan = memberships.find(
    (m) => m.status === "ACTIVE" && m.plan.role_scope === "RENTER",
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-xl border border-[#DCE1E5] bg-white p-3 shadow-card sm:flex-row sm:items-center sm:justify-between">
        <nav
          aria-label="Workspace Navigation"
          className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0"
        >
          {navItems.map((item) => {
            const active = tab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setTab(item.key)}
                className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-[#172B40] text-white shadow-xs"
                    : "text-[#34495E] hover:bg-[#F2F4F5] hover:text-[#172B40]"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="flex flex-wrap items-center gap-2 border-t border-[#F2F4F5] pt-2 text-xs sm:border-t-0 sm:pt-0">
          <Badge tone={isOwnerActive ? "primary" : "accent"}>
            Mode: {user.active_role}
          </Badge>
          {activeOwnerPlan && isOwnerActive && (
            <Badge tone="success">{activeOwnerPlan.plan.name}</Badge>
          )}
          {activeRenterPlan && !isOwnerActive && (
            <Badge tone="success">{activeRenterPlan.plan.name}</Badge>
          )}
        </div>
      </div>

      {tab === "DISCOVERY" && (
        <DiscoveryPanel
          onRequestCreated={() => {
            setTab("NEGOTIATIONS");
          }}
        />
      )}

      {tab === "MY_LISTINGS" && isOwnerActive && <OwnerListingsPanel />}

      {tab === "NEGOTIATIONS" && (
        <NegotiationsPanel
          onRentalConfirmed={(rentalId) => {
            setFocusedRentalId(rentalId);
            setTab("RENTALS");
          }}
        />
      )}

      {tab === "RENTALS" && <RentalsPanel initialRentalId={focusedRentalId} />}

      {tab === "PROFILE" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <Card
              title="Unified Account Profile"
              subtitle="One identity seamlessly backs both your Owner and Renter roles"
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
              <form onSubmit={handleSaveProfile} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Input
                    label="Full Name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                  <Input
                    label="Primary City"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Bengaluru"
                  />
                  <Input
                    label="Neighborhood"
                    value={neighborhood}
                    onChange={(e) => setNeighborhood(e.target.value)}
                    placeholder="Indiranagar"
                  />
                  <Input label="Bio" value={bio} onChange={(e) => setBio(e.target.value)} />
                </div>
                <div className="flex justify-end">
                  <Button type="submit" variant="primary">
                    Save Unified Profile
                  </Button>
                </div>
              </form>
            </Card>
          </div>

          <div className="space-y-4">
            <StatCard
              label="Account Roles"
              value={user.roles.join(" + ")}
              hint={`Currently viewing as ${user.active_role}`}
              tone="primary"
              icon={<UserIcon size={18} />}
            />
            <Card title="Trust & Security">
              <div className="space-y-2.5 text-xs text-[#34495E]">
                <div className="flex items-center justify-between">
                  <span>Email Verification</span>
                  <Badge tone={user.is_verified ? "success" : "neutral"}>
                    {user.is_verified ? "Verified" : "Unverified"}
                  </Badge>
                </div>
                <div className="flex items-center justify-between">
                  <span>Rental-Only Safeguard</span>
                  <Badge tone="accent">Active</Badge>
                </div>
                <p className="border-t border-[#F2F4F5] pt-2 leading-relaxed text-[#5C6873]">
                  Use the header role switcher anytime to alternate between
                  listing items (Owner) and booking nearby rentals (Renter).
                </p>
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "MEMBERSHIPS" && (
        <div className="space-y-6">
          {membershipNotice && <Alert tone="success">{membershipNotice}</Alert>}
          {membershipError && <Alert tone="error">{membershipError}</Alert>}

          <Card
            title="Active Subscriptions"
            subtitle="Server-enforced membership plans & entitlements"
          >
            {loadingMemberships ? (
              <p className="text-sm text-[#5C6873]">
                Loading subscription status...
              </p>
            ) : memberships.filter((m) => m.status === "ACTIVE").length ===
              0 ? (
              <p className="text-sm text-[#5C6873]">
                No paid memberships active yet. Choose a plan below to boost
                entitlements.
              </p>
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {memberships
                  .filter((m) => m.status === "ACTIVE")
                  .map((m) => (
                    <div
                      key={m.id}
                      className="flex items-center justify-between gap-3 rounded-xl border border-[#1E7E4E]/30 bg-[#1E7E4E]/5 p-4"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <CheckCircleIcon
                            size={16}
                            className="text-[#1E7E4E]"
                          />
                          <p className="text-sm font-semibold text-[#172B40]">
                            {m.plan.name}
                          </p>
                          <Badge tone="success">{m.plan.role_scope}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-[#5C6873]">
                          {m.ends_at
                            ? `Valid until ${new Date(m.ends_at).toLocaleDateString()}`
                            : `Active since ${new Date(m.starts_at).toLocaleDateString()}`}
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => void handleCancelMembership(m.id)}
                      >
                        Cancel
                      </Button>
                    </div>
                  ))}
              </div>
            )}
          </Card>

          <Card
            title="Configurable Membership Plans"
            subtitle="Separate Owner and Renter benefit tiers stored directly in PostgreSQL"
          >
            <div className="grid gap-4 md:grid-cols-3">
              {plans.map((plan) => {
                const isActivePlan = memberships.some(
                  (m) => m.status === "ACTIVE" && m.plan.id === plan.id,
                );
                return (
                  <div
                    key={plan.id}
                    className={`flex flex-col justify-between rounded-xl border p-5 transition ${
                      isActivePlan
                        ? "border-[#172B40] bg-[#F8FAFB] ring-2 ring-[#D99A36]/40"
                        : "border-[#DCE1E5] bg-white hover:border-[#C6CDD4]"
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <Badge
                          tone={
                            plan.role_scope === "OWNER" ? "primary" : "accent"
                          }
                        >
                          {plan.role_scope}
                        </Badge>
                        <span className="text-xs font-semibold uppercase tracking-wide text-[#5C6873]">
                          {plan.tier}
                        </span>
                      </div>
                      <h3 className="mt-3 text-base font-bold text-[#172B40]">
                        {plan.name}
                      </h3>
                      <p className="mt-1 text-2xl font-bold tracking-tight text-[#172B40]">
                        ₹{(plan.monthly_price_paise / 100).toFixed(0)}
                        <span className="text-xs font-normal text-[#5C6873]">
                          {" "}
                          / {plan.billing_interval_days}d
                        </span>
                      </p>
                      <p className="mt-2 text-xs leading-relaxed text-[#5C6873]">
                        {plan.description}
                      </p>
                    </div>
                    <Button
                      variant={
                        isActivePlan
                          ? "outline"
                          : plan.tier === "PRO"
                            ? "accent"
                            : "primary"
                      }
                      disabled={isActivePlan}
                      className="mt-5 w-full"
                      onClick={() => void handleSubscribe(plan.id)}
                    >
                      {isActivePlan ? "Current Active Plan" : "Select Plan"}
                    </Button>
                  </div>
                );
              })}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
