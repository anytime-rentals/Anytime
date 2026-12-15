"use client";

import {
  Suspense,
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { useSearchParams } from "next/navigation";
import {
  Alert,
  AnytimeLogo,
  AuthPanel,
  Badge,
  Button,
  CalendarIcon,
  Card,
  CheckCircleIcon,
  Input,
  MapPinIcon,
  MessageSquareIcon,
  Modal,
  PackageIcon,
  PlusIcon,
  SearchIcon,
  ShieldCheckIcon,
  StatCard,
  UserIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  CategoryNode,
  ItemSummary,
  MembershipPlan,
  UserMembership,
} from "@anytime/shared-types";
import { DiscoveryPanel } from "../components/DiscoveryPanel";
import { LocationPickerModal } from "../components/LocationPickerModal";
import { MarketplaceHome } from "../components/MarketplaceHome";
import { NegotiationsPanel } from "../components/NegotiationsPanel";
import { OwnerListingsPanel } from "../components/OwnerListingsPanel";
import { RentalsPanel } from "../components/RentalsPanel";
import {
  loadPreferredLocation,
  savePreferredLocation,
  type PreferredLocation,
} from "../lib/locationPreference";

type WebTab =
  | "HOME"
  | "DISCOVERY"
  | "MY_LISTINGS"
  | "NEGOTIATIONS"
  | "RENTALS"
  | "PROFILE"
  | "MEMBERSHIPS";

export default function WebWorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#FFF9E8] p-8 text-sm text-[#737373]">
          Loading Anytime marketplace...
        </div>
      }
    >
      <MarketplaceShell />
    </Suspense>
  );
}

function MarketplaceShell() {
  const searchParams = useSearchParams();
  const { user, client, updateProfile, switchRole, logout } = useAuth();

  const [tab, setTab] = useState<WebTab>("HOME");
  const [focusedRentalId, setFocusedRentalId] = useState<string | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [locationModalOpen, setLocationModalOpen] = useState(false);
  const [headerQuery, setHeaderQuery] = useState("");

  const [categories, setCategories] = useState<CategoryNode[]>([]);
  const [popularItems, setPopularItems] = useState<ItemSummary[]>([]);
  const [recentItems, setRecentItems] = useState<ItemSummary[]>([]);
  const [homeLoading, setHomeLoading] = useState(true);

  const [preferredLocation, setPreferredLocation] =
    useState<PreferredLocation | null>(null);
  const [locationReady, setLocationReady] = useState(false);

  const [discoveryQuery, setDiscoveryQuery] = useState("");
  const [discoveryCategoryId, setDiscoveryCategoryId] = useState("");
  const [discoverySubcategoryId, setDiscoverySubcategoryId] = useState("");

  const [fullName, setFullName] = useState("");
  const [city, setCity] = useState("");
  const [neighborhood, setNeighborhood] = useState("");
  const [bio, setBio] = useState("");
  const [profileNotice, setProfileNotice] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);

  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [memberships, setMemberships] = useState<UserMembership[]>([]);
  const [membershipNotice, setMembershipNotice] = useState<string | null>(null);
  const [membershipError, setMembershipError] = useState<string | null>(null);
  const [loadingMemberships, setLoadingMemberships] = useState(false);

  // Sync URL query param (?tab=NEGOTIATIONS, etc.)
  useEffect(() => {
    const paramTab = searchParams.get("tab")?.toUpperCase();
    if (
      paramTab === "HOME" ||
      paramTab === "DISCOVERY" ||
      paramTab === "MY_LISTINGS" ||
      paramTab === "NEGOTIATIONS" ||
      paramTab === "RENTALS" ||
      paramTab === "PROFILE" ||
      paramTab === "MEMBERSHIPS"
    ) {
      setTab(paramTab);
    }
  }, [searchParams]);

  // Location-Based Default View initialization:
  // 1) Use saved preferred location (manual prioritized over GPS)
  // 2) Only read browser GPS automatically if permission is already granted
  // 3) Never fabricate a city or demo coordinates if unavailable
  useEffect(() => {
    const saved = loadPreferredLocation();
    if (saved) {
      setPreferredLocation(saved);
      setLocationReady(true);
      return;
    }

    let cancelled = false;
    async function checkGrantedGeolocation() {
      if (
        typeof navigator === "undefined" ||
        !navigator.geolocation ||
        !navigator.permissions?.query
      ) {
        if (!cancelled) setLocationReady(true);
        return;
      }
      try {
        const perm = await navigator.permissions.query({
          name: "geolocation",
        });
        if (perm.state === "granted") {
          navigator.geolocation.getCurrentPosition(
            (pos) => {
              if (cancelled) return;
              const gpsLoc: PreferredLocation = {
                label: "Current GPS Location",
                latitude: Number(pos.coords.latitude.toFixed(6)),
                longitude: Number(pos.coords.longitude.toFixed(6)),
                source: "gps",
              };
              setPreferredLocation(gpsLoc);
              savePreferredLocation(gpsLoc);
              setLocationReady(true);
            },
            () => {
              if (!cancelled) setLocationReady(true);
            },
            { enableHighAccuracy: false, timeout: 6000 },
          );
          return;
        }
      } catch {
        // Ignore Permissions API unsupported browsers gracefully.
      }
      if (!cancelled) setLocationReady(true);
    }

    void checkGrantedGeolocation();
    return () => {
      cancelled = true;
    };
  }, []);

  // Load DB categories + homepage catalog shelves
  const loadHomeData = useCallback(async () => {
    if (!locationReady) return;
    setHomeLoading(true);
    try {
      const [cats, popular, recent] = await Promise.all([
        client.getCategories().catch(() => []),
        client
          .discoverItems({
            lat: preferredLocation?.latitude,
            lng: preferredLocation?.longitude,
            radius_km: preferredLocation ? 25 : undefined,
            sort: preferredLocation ? "distance" : "newest",
            limit: 8,
          })
          .catch(() => ({ items: [], total: 0 })),
        client
          .discoverItems({ sort: "newest", limit: 12 })
          .catch(() => ({ items: [], total: 0 })),
      ]);
      setCategories(cats);
      setPopularItems(popular.items);
      setRecentItems(recent.items);
    } finally {
      setHomeLoading(false);
    }
  }, [client, locationReady, preferredLocation]);

  useEffect(() => {
    void loadHomeData();
  }, [loadHomeData]);

  // Sync profile fields when logged in
  useEffect(() => {
    if (!user) return;
    setFullName(user.profile.full_name);
    setCity(user.profile.city ?? "");
    setNeighborhood(user.profile.neighborhood ?? "");
    setBio(user.profile.bio ?? "");
  }, [user]);

  const loadMembershipData = useCallback(async () => {
    if (!user) return;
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
  }, [client, user]);

  useEffect(() => {
    if (user && tab === "MEMBERSHIPS") {
      void loadMembershipData();
    }
  }, [loadMembershipData, tab, user]);

  function handleSelectPreferredLocation(next: PreferredLocation | null) {
    setPreferredLocation(next);
    savePreferredLocation(next);
  }

  function handleNavigateSearch(params: {
    q?: string;
    categoryId?: string;
    subcategoryId?: string;
  }) {
    setDiscoveryQuery(params.q ?? "");
    setDiscoveryCategoryId(params.categoryId ?? "");
    setDiscoverySubcategoryId(params.subcategoryId ?? "");
    setTab("DISCOVERY");
  }

  function handleHeaderSearchSubmit(e: FormEvent) {
    e.preventDefault();
    handleNavigateSearch({ q: headerQuery.trim() || undefined });
  }

  async function handleListYourItem() {
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    if (user.active_role !== "OWNER" && user.roles.includes("OWNER")) {
      await switchRole("OWNER");
    }
    setTab("MY_LISTINGS");
  }

  function requireSignedIn(targetTab: WebTab) {
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    setTab(targetTab);
  }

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

  const isOwnerActive = user?.active_role === "OWNER";
  const privateTabs: Array<{ key: WebTab; label: string; icon: ReactNode }> = [
    ...(isOwnerActive
      ? [
          {
            key: "MY_LISTINGS" as WebTab,
            label: "My Listings",
            icon: <PackageIcon size={14} />,
          },
        ]
      : []),
    {
      key: "NEGOTIATIONS",
      label: "Negotiations",
      icon: <MessageSquareIcon size={14} />,
    },
    {
      key: "RENTALS",
      label: "Rentals",
      icon: <CalendarIcon size={14} />,
    },
    {
      key: "MEMBERSHIPS",
      label: "Plans",
      icon: <ShieldCheckIcon size={14} />,
    },
    {
      key: "PROFILE",
      label: "Profile",
      icon: <UserIcon size={14} />,
    },
  ];

  return (
    <div id="top" className="min-h-screen bg-[#FFF9E8] text-[#242424]">
      {/* Marketplace Top Header */}
      <header className="sticky top-0 z-30 border-b border-[#EAEAEA] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => setTab("HOME")}
              className="text-left focus:outline-none"
            >
              <AnytimeLogo subtitle="Rent what you need." size="sm" />
            </button>

            <button
              type="button"
              onClick={() => setLocationModalOpen(true)}
              className="inline-flex max-w-[200px] items-center gap-1.5 rounded-full border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-1.5 text-xs font-semibold text-[#242424] transition hover:border-[#D99B00]"
            >
              <MapPinIcon size={13} className="shrink-0 text-[#D99B00]" />
              <span className="truncate">
                {preferredLocation
                  ? preferredLocation.city ?? preferredLocation.label
                  : "Choose location"}
              </span>
            </button>
          </div>

          <form
            onSubmit={handleHeaderSearchSubmit}
            className="order-3 flex w-full items-center gap-2 md:order-2 md:max-w-sm lg:max-w-md"
          >
            <div className="relative flex-1">
              <SearchIcon
                size={15}
                className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
              />
              <input
                value={headerQuery}
                onChange={(e) => setHeaderQuery(e.target.value)}
                placeholder="Search items to rent..."
                aria-label="Header Search"
                className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424] placeholder:text-[#737373] focus:border-[#D99B00] focus:bg-white focus:outline-none"
              />
            </div>
            <Button type="submit" variant="primary" size="sm">
              Search
            </Button>
          </form>

          <div className="order-2 flex flex-wrap items-center gap-2 md:order-3">
            <Button
              variant={tab === "DISCOVERY" ? "accent" : "ghost"}
              size="sm"
              onClick={() => setTab("DISCOVERY")}
            >
              Browse Categories
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleListYourItem()}
            >
              <PlusIcon size={14} /> List Your Item
            </Button>

            {user ? (
              <div className="flex flex-wrap items-center gap-1.5">
                {user.roles.includes("OWNER") &&
                  user.roles.includes("RENTER") && (
                    <Button
                      variant="accent"
                      size="sm"
                      onClick={() =>
                        void switchRole(
                          user.active_role === "OWNER" ? "RENTER" : "OWNER",
                        )
                      }
                    >
                      {user.active_role} View
                    </Button>
                  )}
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void logout(false)}
                >
                  Sign Out
                </Button>
              </div>
            ) : (
              <Button
                variant="primary"
                size="sm"
                onClick={() => setAuthModalOpen(true)}
              >
                Sign In / Join
              </Button>
            )}
          </div>
        </div>

        {/* Workspace Secondary Bar when Signed In or Exploring */}
        {user && (
          <div className="border-t border-[#EAEAEA] bg-[#FFF9E8]/70">
            <div className="no-scrollbar mx-auto flex max-w-7xl items-center gap-1.5 overflow-x-auto px-4 py-2 sm:px-6">
              <button
                type="button"
                onClick={() => setTab("HOME")}
                className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "HOME"
                    ? "bg-[#F5C542] text-[#242424]"
                    : "text-[#737373] hover:text-[#242424]"
                }`}
              >
                Home
              </button>
              <button
                type="button"
                onClick={() => setTab("DISCOVERY")}
                className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "DISCOVERY"
                    ? "bg-[#F5C542] text-[#242424]"
                    : "text-[#737373] hover:text-[#242424]"
                }`}
              >
                Map & Search
              </button>
              {privateTabs.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => requireSignedIn(item.key)}
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    tab === item.key
                      ? "bg-[#F5C542] text-[#242424]"
                      : "text-[#737373] hover:text-[#242424]"
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">
        {tab === "HOME" && (
          <MarketplaceHome
            categories={categories}
            popularItems={popularItems}
            recentItems={recentItems}
            loading={homeLoading}
            preferredLocation={preferredLocation}
            onOpenLocationPicker={() => setLocationModalOpen(true)}
            onSearchSubmit={handleNavigateSearch}
            onListYourItem={() => void handleListYourItem()}
          />
        )}

        {tab === "DISCOVERY" && (
          <DiscoveryPanel
            categories={categories}
            preferredLocation={preferredLocation}
            onOpenLocationPicker={() => setLocationModalOpen(true)}
            initialQuery={discoveryQuery}
            initialCategoryId={discoveryCategoryId}
            initialSubcategoryId={discoverySubcategoryId}
          />
        )}

        {tab === "MY_LISTINGS" && (
          user ? (
            <OwnerListingsPanel categories={categories} />
          ) : (
            <Card title="Sign In Required">
              <Button variant="primary" onClick={() => setAuthModalOpen(true)}>
                Sign In as Owner
              </Button>
            </Card>
          )
        )}

        {tab === "NEGOTIATIONS" && (
          user ? (
            <NegotiationsPanel
              onRentalConfirmed={(rentalId) => {
                setFocusedRentalId(rentalId);
                setTab("RENTALS");
              }}
            />
          ) : (
            <Card title="Sign In Required">
              <Button variant="primary" onClick={() => setAuthModalOpen(true)}>
                Sign In to View Negotiations
              </Button>
            </Card>
          )
        )}

        {tab === "RENTALS" && (
          user ? (
            <RentalsPanel initialRentalId={focusedRentalId} />
          ) : (
            <Card title="Sign In Required">
              <Button variant="primary" onClick={() => setAuthModalOpen(true)}>
                Sign In to View Rentals
              </Button>
            </Card>
          )
        )}

        {tab === "PROFILE" && user && (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <Card
                title="Unified Account Profile"
                subtitle="One identity backs both your Owner and Renter roles"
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
                      placeholder="Your city"
                    />
                    <Input
                      label="Neighborhood"
                      value={neighborhood}
                      onChange={(e) => setNeighborhood(e.target.value)}
                      placeholder="Area / locality"
                    />
                    <Input
                      label="Bio"
                      value={bio}
                      onChange={(e) => setBio(e.target.value)}
                    />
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
                hint={`Active view: ${user.active_role}`}
                tone="primary"
                icon={<UserIcon size={18} />}
              />
              <Card title="Trust & Privacy">
                <div className="space-y-2.5 text-xs text-[#737373]">
                  <div className="flex items-center justify-between">
                    <span className="text-[#242424]">Email Status</span>
                    <Badge tone={user.is_verified ? "success" : "neutral"}>
                      {user.is_verified ? "Verified" : "Unverified"}
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#242424]">Marketplace Rule</span>
                    <Badge tone="accent">Rental Only</Badge>
                  </div>
                </div>
              </Card>
            </div>
          </div>
        )}

        {tab === "MEMBERSHIPS" && user && (
          <div className="space-y-6">
            {membershipNotice && <Alert tone="success">{membershipNotice}</Alert>}
            {membershipError && <Alert tone="error">{membershipError}</Alert>}

            <Card
              title="Active Subscriptions"
              subtitle="Server-enforced membership plans & entitlements"
            >
              {loadingMemberships ? (
                <p className="text-sm text-[#737373]">
                  Loading subscription status...
                </p>
              ) : memberships.filter((m) => m.status === "ACTIVE").length ===
                0 ? (
                <p className="text-sm text-[#737373]">
                  No paid memberships active yet. Choose a plan below.
                </p>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {memberships
                    .filter((m) => m.status === "ACTIVE")
                    .map((m) => (
                      <div
                        key={m.id}
                        className="flex items-center justify-between gap-3 rounded-2xl border border-[#BBF7D0] bg-[#EAF7EE] p-4"
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <CheckCircleIcon
                              size={16}
                              className="text-[#166534]"
                            />
                            <p className="text-sm font-bold text-[#242424]">
                              {m.plan.name}
                            </p>
                            <Badge tone="success">{m.plan.role_scope}</Badge>
                          </div>
                          <p className="mt-1 text-xs text-[#737373]">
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
              subtitle="Owner and Renter benefit tiers stored directly in PostgreSQL"
            >
              <div className="grid gap-4 md:grid-cols-3">
                {plans.map((plan) => {
                  const isActivePlan = memberships.some(
                    (m) => m.status === "ACTIVE" && m.plan.id === plan.id,
                  );
                  return (
                    <div
                      key={plan.id}
                      className={`flex flex-col justify-between rounded-2xl border p-5 transition ${
                        isActivePlan
                          ? "border-[#D99B00] bg-[#FFF9E8] ring-2 ring-[#F5C542]"
                          : "border-[#EAEAEA] bg-white hover:border-[#D99B00]"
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
                          <span className="text-xs font-bold uppercase tracking-wide text-[#737373]">
                            {plan.tier}
                          </span>
                        </div>
                        <h3 className="mt-3 text-base font-bold text-[#242424]">
                          {plan.name}
                        </h3>
                        <p className="mt-1 text-2xl font-extrabold text-[#242424]">
                          ₹{(plan.monthly_price_paise / 100).toFixed(0)}
                          <span className="text-xs font-normal text-[#737373]">
                            {" "}
                            / {plan.billing_interval_days}d
                          </span>
                        </p>
                        <p className="mt-2 text-xs leading-relaxed text-[#737373]">
                          {plan.description}
                        </p>
                      </div>
                      <Button
                        variant={isActivePlan ? "outline" : "primary"}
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
      </main>

      <Modal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        title="Sign in or Create Account"
        subtitle="One unified Anytime account for both Renting and Listing"
        maxWidth="md"
      >
        <AuthPanel
          appName="Anytime"
          allowRegistration={true}
          onSuccess={() => setAuthModalOpen(false)}
        />
      </Modal>

      <LocationPickerModal
        open={locationModalOpen}
        onClose={() => setLocationModalOpen(false)}
        currentLocation={preferredLocation}
        onSelect={handleSelectPreferredLocation}
      />
    </div>
  );
}
