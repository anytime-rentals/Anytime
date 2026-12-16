"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  ArrowRightIcon,
  Badge,
  Button,
  Card,
  CardSkeletonGrid,
  CheckCircleIcon,
  ClockIcon,
  DataTable,
  DeliveryChatPanel,
  EmptyState,
  HandoverVerificationCard,
  Input,
  MapPinIcon,
  NotificationBellMenu,
  PackageIcon,
  ProtectedAuthShell,
  RefreshIcon,
  ShieldCheckIcon,
  StatCard,
  StatusTimeline,
  TruckIcon,
  UserIcon,
  useAuth,
  type TimelineStep,
} from "@anytime/design-system";
import type {
  DeliveryJob,
  DeliveryPartnerSummary,
  HandoverType,
  HandoverVerificationSummary,
  MapRuntimeConfig,
  RentalEvidence,
} from "@anytime/shared-types";
import { PartnerLiveGpsCard } from "../components/PartnerLiveGpsCard";
import { PartnerTrustPanel } from "../components/PartnerTrustPanel";

type DeliveryTab = "AVAILABLE" | "MY_JOBS" | "HISTORY" | "PROFILE";

const ACTIVE_OR_ASSIGNED_STATUSES = new Set([
  "ACCEPTED",
  "PARTNER_TO_PICKUP",
  "ITEM_COLLECTED",
  "IN_TRANSIT",
]);

function getRequiredActionLabel(job: DeliveryJob): string {
  switch (job.status) {
    case "ACCEPTED":
      return "Start Pickup Route";
    case "PARTNER_TO_PICKUP":
      return "Show Collection Code";
    case "ITEM_COLLECTED":
      return "Begin Transit";
    case "IN_TRANSIT":
      return "Verify Drop-off Code";
    case "OFFERED":
      return "Respond to Offer";
    case "PENDING_ASSIGNMENT":
      return "Accept Job";
    default:
      return job.status;
  }
}

export default function DeliveryWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Delivery Partner"
      roleLabel="Partner Portal"
      allowedRoles={["DELIVERY_PARTNER"]}
      allowRegistration
      registrationType="DELIVERY_PARTNER"
    >
      <DeliveryPartnerDashboard />
    </ProtectedAuthShell>
  );
}

function DeliveryPartnerDashboard() {
  const { user, client, refreshUser } = useAuth();
  const [tab, setTab] = useState<DeliveryTab>("AVAILABLE");
  const [summary, setSummary] = useState<DeliveryPartnerSummary | null>(null);
  const [availableJobs, setAvailableJobs] = useState<DeliveryJob[]>([]);
  const [myJobs, setMyJobs] = useState<DeliveryJob[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [historySearch, setHistorySearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  const [handoversByJob, setHandoversByJob] = useState<
    Record<string, HandoverVerificationSummary[]>
  >({});
  const [generatedCodes, setGeneratedCodes] = useState<Record<string, string>>(
    {},
  );
  const [reasonInputs, setReasonInputs] = useState<Record<string, string>>({});
  const [jobEvidence, setJobEvidence] = useState<
    Record<string, RentalEvidence[]>
  >({});
  const [incidentFiles, setIncidentFiles] = useState<
    Record<string, File | null>
  >({});
  const [incidentNotes, setIncidentNotes] = useState<Record<string, string>>(
    {},
  );
  const [incidentPreviews, setIncidentPreviews] = useState<
    Record<string, string>
  >({});
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);

  const [vehicleType, setVehicleType] = useState(
    user?.delivery_partner_profile?.vehicle_type ?? "",
  );
  const [vehicleDetails, setVehicleDetails] = useState(
    user?.delivery_partner_profile?.vehicle_details ?? "",
  );
  const [serviceArea, setServiceArea] = useState(
    user?.delivery_partner_profile?.service_area ?? "",
  );
  const [licenseNumber, setLicenseNumber] = useState(
    user?.delivery_partner_profile?.license_number ?? "",
  );
  const [verificationDocRef, setVerificationDocRef] = useState(
    user?.delivery_partner_profile?.verification_doc_ref ?? "",
  );
  const [contactPhone, setContactPhone] = useState(
    user?.delivery_partner_profile?.contact_phone ?? "",
  );
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!user?.delivery_partner_profile) return;
    const dp = user.delivery_partner_profile;
    setVehicleType(dp.vehicle_type);
    setVehicleDetails(dp.vehicle_details ?? "");
    setServiceArea(dp.service_area);
    setLicenseNumber(dp.license_number ?? "");
    setVerificationDocRef(dp.verification_doc_ref ?? "");
    setContactPhone(dp.contact_phone ?? "");
  }, [user]);

  const isApproved =
    user?.delivery_partner_profile?.approval_status === "APPROVED";

  const loadDeliveryData = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    if (!isApproved) {
      setSummary(null);
      setAvailableJobs([]);
      setMyJobs([]);
      setLoading(false);
      return;
    }
    try {
      const [sum, mine] = await Promise.all([
        client.getDeliverySummary(),
        client.getMyDeliveryJobs(),
      ]);
      setSummary(sum);
      setMyJobs(mine);

      const activeJobsList = mine.filter((j) =>
        ACTIVE_OR_ASSIGNED_STATUSES.has(j.status),
      );
      setSelectedJobId((prev) => {
        if (prev && mine.some((j) => j.id === prev)) return prev;
        return activeJobsList[0]?.id ?? mine[0]?.id ?? null;
      });

      const activeForHandovers = mine.filter(
        (j) =>
          j.status === "PARTNER_TO_PICKUP" ||
          j.status === "ITEM_COLLECTED" ||
          j.status === "IN_TRANSIT",
      );
      if (activeForHandovers.length > 0) {
        const entries = await Promise.all(
          activeForHandovers.map(async (j) => {
            try {
              const hs = await client.getJobHandovers(j.id);
              return [j.id, hs] as const;
            } catch {
              return [j.id, []] as const;
            }
          }),
        );
        setHandoversByJob(Object.fromEntries(entries));
      } else {
        setHandoversByJob({});
      }

      if (mine.length > 0) {
        const evEntries = await Promise.all(
          mine.map(async (j) => {
            try {
              const evs = await client.getDeliveryJobEvidence(j.id);
              return [j.id, evs] as const;
            } catch {
              return [j.id, []] as const;
            }
          }),
        );
        setJobEvidence(Object.fromEntries(evEntries));
      } else {
        setJobEvidence({});
      }

      if (user.delivery_partner_profile?.is_available) {
        const avail = await client.getAvailableDeliveryJobs();
        setAvailableJobs(avail);
      } else {
        setAvailableJobs([]);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load delivery jobs.",
      );
    } finally {
      setLoading(false);
    }
  }, [client, isApproved, user]);

  useEffect(() => {
    void loadDeliveryData();
  }, [loadDeliveryData]);

  useEffect(() => {
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client]);

  if (!user) return null;

  const partner = user.delivery_partner_profile;
  const approvalTone =
    partner?.approval_status === "APPROVED"
      ? "success"
      : partner?.approval_status === "PENDING"
        ? "accent"
        : "neutral";

  const activeJobs = myJobs.filter((j) =>
    ACTIVE_OR_ASSIGNED_STATUSES.has(j.status),
  );
  const completedOrEndedJobs = myJobs.filter(
    (j) => !ACTIVE_OR_ASSIGNED_STATUSES.has(j.status),
  );
  const filteredHistory = completedOrEndedJobs.filter((j) => {
    const q = historySearch.trim().toLowerCase();
    return (
      !q ||
      j.job_code.toLowerCase().includes(q) ||
      j.rental_code.toLowerCase().includes(q) ||
      j.city.toLowerCase().includes(q)
    );
  });
  const selectedJob =
    activeJobs.find((j) => j.id === selectedJobId) ??
    myJobs.find((j) => j.id === selectedJobId) ??
    activeJobs[0] ??
    myJobs[0] ??
    null;

  async function toggleAvailability() {
    if (!partner) return;
    setActing(true);
    setNotice(null);
    setError(null);
    try {
      await client.updateDeliveryProfile({
        is_available: !partner.is_available,
      });
      await refreshUser();
      setNotice(
        `Availability switched ${!partner.is_available ? "ON" : "OFF"}.`,
      );
      await loadDeliveryData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update availability.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleSaveProfile(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setNotice(null);
    setError(null);
    try {
      await client.updateDeliveryProfile({
        vehicle_type: vehicleType,
        vehicle_details: vehicleDetails || undefined,
        service_area: serviceArea,
        license_number: licenseNumber || undefined,
        verification_doc_ref: verificationDocRef || undefined,
        contact_phone: contactPhone || undefined,
      });
      await refreshUser();
      setNotice("Delivery partner profile updated.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to update partner profile.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function runJobAction(fn: () => Promise<unknown>, successMsg: string) {
    setActing(true);
    setNotice(null);
    setError(null);
    try {
      await fn();
      setNotice(successMsg);
      await loadDeliveryData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setActing(false);
    }
  }

  function buildDeliverySteps(job: DeliveryJob): TimelineStep[] {
    const failedOrCancelled =
      job.status === "FAILED" || job.status === "CANCELLED";
    const order = [
      "ACCEPTED",
      "PARTNER_TO_PICKUP",
      "ITEM_COLLECTED",
      "IN_TRANSIT",
    ];
    const doneFinal =
      job.status === "DELIVERED" || job.status === "RETURNED_TO_ORIGIN";
    const idx = doneFinal ? 99 : order.indexOf(job.status);

    const makeStatus = (
      stepIdx: number,
    ): "done" | "current" | "upcoming" | "error" => {
      if (failedOrCancelled) return stepIdx === 0 ? "done" : "error";
      if (idx > stepIdx) return "done";
      if (idx === stepIdx) return "current";
      return "upcoming";
    };

    return [
      { key: "acc", label: "Accepted", status: makeStatus(0) },
      { key: "pickup", label: "To Pickup", status: makeStatus(1) },
      { key: "collect", label: "Collected", status: makeStatus(2) },
      { key: "transit", label: "In Transit", status: makeStatus(3) },
      {
        key: "done",
        label: job.leg_type === "RETURN" ? "Returned" : "Delivered",
        status: failedOrCancelled
          ? "error"
          : doneFinal
            ? "done"
            : "upcoming",
      },
    ];
  }

  return (
    <div className="space-y-5">
      {/* Top Partner Dispatch Header */}
      <div className="flex flex-col gap-4 rounded-xl border border-[#EAEAEA] bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={approvalTone}>
              ACCOUNT: {partner?.approval_status ?? "UNKNOWN"}
            </Badge>
            <Badge tone={partner?.is_available ? "success" : "neutral"}>
              {partner?.is_available ? "ONLINE & ACCEPTING" : "OFFLINE"}
            </Badge>
            <span className="text-xs font-medium text-[#737373]">
              Area: <strong className="text-[#242424]">{partner?.service_area ?? "N/A"}</strong> •
              Vehicle: <strong className="text-[#242424]">{partner?.vehicle_type ?? "Unset"}</strong>
            </span>
          </div>
          <h1 className="pt-1 text-2xl font-extrabold tracking-tight text-[#242424]">
            Delivery Dispatch Operations
          </h1>
          <p className="text-xs text-[#737373]">
            Signed in as {user.email}. Pickup and return legs are linked by
            Rental ID; customer addresses stay masked until acceptance.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <NotificationBellMenu
            client={client}
            onNavigate={() => setTab("MY_JOBS")}
            onOpenPreferences={() => setTab("PROFILE")}
          />
          <Button
            variant={partner?.is_available ? "outline" : "primary"}
            disabled={acting}
            onClick={() => void toggleAvailability()}
          >
            {partner?.is_available ? "Switch Offline" : "Go Online"}
          </Button>
          <Button variant="outline" onClick={() => void loadDeliveryData()}>
            <RefreshIcon size={14} /> Refresh
          </Button>
        </div>
      </div>

      {partner?.rejection_reason && (
        <Alert tone="error">Note from Admin: {partner.rejection_reason}</Alert>
      )}

      {/* Clean KPI Row */}
      {isApproved && summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <StatCard
            label="Available Pool"
            value={summary.available_jobs_count}
            tone="primary"
            icon={<PackageIcon size={16} />}
          />
          <StatCard
            label="Assigned"
            value={summary.assigned_jobs_count}
            tone="primary"
            icon={<ClockIcon size={16} />}
          />
          <StatCard
            label="Active Transit"
            value={summary.active_jobs_count}
            tone="accent"
            icon={<TruckIcon size={16} />}
          />
          <StatCard
            label="Completed"
            value={summary.completed_jobs_count}
            tone="success"
            icon={<CheckCircleIcon size={16} />}
          />
          <StatCard
            label="Cancelled / Failed"
            value={summary.cancelled_or_failed_jobs_count}
            tone="neutral"
            icon={<ShieldCheckIcon size={16} />}
          />
          <StatCard
            label="Completed Fees"
            value={`₹${(summary.recorded_completed_fees_paise / 100).toFixed(0)}`}
            tone="success"
            icon={<TruckIcon size={16} />}
          />
        </div>
      )}

      {/* Dispatch Navigation Bar */}
      <nav
        aria-label="Partner Dispatch Sections"
        className="grid grid-cols-2 gap-1.5 rounded-xl border border-[#EAEAEA] bg-white p-1.5 sm:flex sm:flex-wrap sm:items-center"
      >
        {(
          [
            {
              key: "AVAILABLE",
              label: `Available Jobs (${availableJobs.length})`,
              icon: <PackageIcon size={14} />,
            },
            {
              key: "MY_JOBS",
              label: `Active Dispatch (${activeJobs.length})`,
              icon: <TruckIcon size={14} />,
            },
            {
              key: "HISTORY",
              label: `Earnings & History (${completedOrEndedJobs.length})`,
              icon: <CheckCircleIcon size={14} />,
            },
            {
              key: "PROFILE",
              label: "Vehicle & Service Area",
              icon: <UserIcon size={14} />,
            },
          ] as const
        ).map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key)}
            className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              tab === item.key
                ? "bg-[#F5C542] text-[#242424]"
                : "text-[#737373] hover:bg-[#FFF9E8] hover:text-[#242424]"
            }`}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}
      </nav>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {!isApproved && tab !== "PROFILE" && (
        <EmptyState
          icon={<ShieldCheckIcon size={22} />}
          title="Partner Approval Required"
          description="Only APPROVED delivery partners can inspect and accept delivery legs. Review your vehicle and verification details while Admin processes approval."
          action={
            <Button variant="primary" onClick={() => setTab("PROFILE")}>
              Review Partner Profile
            </Button>
          }
        />
      )}

      {/* TAB 1: Available Jobs Pool */}
      {isApproved && tab === "AVAILABLE" && (
        <div className="space-y-4">
          {loading ? (
            <CardSkeletonGrid
              count={4}
              columnsClass="grid gap-4 md:grid-cols-2 lg:grid-cols-3"
            />
          ) : !partner?.is_available ? (
            <EmptyState
              icon={<ClockIcon size={22} />}
              title="You Are Currently Offline"
              description={`Switch availability ON above to claim open delivery legs in ${partner?.service_area}.`}
              action={
                <Button
                  variant="primary"
                  disabled={acting}
                  onClick={() => void toggleAvailability()}
                >
                  Go Online Now
                </Button>
              }
            />
          ) : availableJobs.length === 0 ? (
            <EmptyState
              icon={<PackageIcon size={22} />}
              title="No Open Jobs in Your Service Area"
              description={`No pending ${partner?.service_area} delivery legs are currently available.`}
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {availableJobs.map((job) => (
                <div
                  key={job.id}
                  className="flex flex-col justify-between rounded-xl border border-[#EAEAEA] bg-white p-5 transition hover:border-[#D99B00]"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-mono text-xs font-bold text-[#737373]">
                          {job.job_code} • {job.leg_type} LEG
                        </span>
                        <h2 className="mt-0.5 text-base font-bold text-[#242424]">
                          Rental {job.rental_code}
                        </h2>
                      </div>
                      <Badge tone="accent">{job.status}</Badge>
                    </div>

                    <div className="mt-3 flex items-baseline justify-between rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2.5">
                      <div>
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-[#737373]">
                          Partner Fee
                        </p>
                        <p className="text-xl font-extrabold text-[#242424] tabular-nums">
                          ₹{(job.delivery_fee_paise / 100).toFixed(0)}
                        </p>
                      </div>
                      <div className="text-right text-xs text-[#737373]">
                        <p className="font-semibold text-[#242424]">{job.city}</p>
                        {job.estimated_distance_km != null && (
                          <p>~{job.estimated_distance_km} km est.</p>
                        )}
                      </div>
                    </div>

                    <div className="mt-3 flex items-center gap-2 rounded-lg border border-[#EAEAEA] px-3 py-2 text-xs text-[#242424]">
                      <MapPinIcon size={14} className="shrink-0 text-[#D99B00]" />
                      <span className="truncate font-semibold">
                        {job.origin_neighborhood ?? job.city}
                      </span>
                      <ArrowRightIcon size={13} className="shrink-0 text-[#737373]" />
                      <span className="truncate font-semibold">
                        {job.destination_neighborhood ?? job.city}
                      </span>
                    </div>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#EAEAEA] pt-3">
                    <span className="text-[11px] font-semibold text-[#737373]">
                      Action: {getRequiredActionLabel(job)}
                    </span>
                    <div className="flex gap-2">
                      {job.status === "OFFERED" && (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={acting}
                          onClick={() =>
                            void runJobAction(
                              () =>
                                client.rejectDeliveryJob(
                                  job.id,
                                  "Unavailable right now",
                                ),
                              `Declined offer ${job.job_code}.`,
                            )
                          }
                        >
                          Decline
                        </Button>
                      )}
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={acting}
                        onClick={() =>
                          void runJobAction(
                            async () => {
                              await client.acceptDeliveryJob(job.id);
                              setSelectedJobId(job.id);
                              setTab("MY_JOBS");
                            },
                            `Accepted job ${job.job_code}.`,
                          )
                        }
                      >
                        Accept Job
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: Integrated Split Operations Workspace */}
      {isApproved && tab === "MY_JOBS" && (
        <div>
          {myJobs.length === 0 ? (
            <EmptyState
              icon={<TruckIcon size={22} />}
              title="No Assigned Delivery Jobs"
              description="Accept an open leg from Available Jobs to unlock exact addresses, live GPS streaming, and In-App Handover verification."
              action={
                <Button variant="primary" onClick={() => setTab("AVAILABLE")}>
                  Browse Available Jobs
                </Button>
              }
            />
          ) : (
            <div className="grid items-start gap-5 lg:grid-cols-12">
              {/* Left Column: Queue Switcher */}
              <div className="min-w-0 space-y-2.5 lg:col-span-4">
                <p className="px-1 text-[11px] font-bold uppercase tracking-wider text-[#737373]">
                  Your Assigned Queue ({myJobs.length})
                </p>
                {myJobs.map((job) => {
                  const selected = selectedJob?.id === job.id;
                  return (
                    <button
                      key={job.id}
                      type="button"
                      onClick={() => setSelectedJobId(job.id)}
                      className={`w-full rounded-xl border p-3.5 text-left transition ${
                        selected
                          ? "border-[#D99B00] bg-[#FFF1BD]/55 ring-1 ring-[#F5C542]"
                          : "border-[#EAEAEA] bg-white hover:border-[#D99B00]/60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-[#242424]">
                          {job.job_code} • {job.leg_type}
                        </span>
                        <Badge
                          tone={
                            job.status === "DELIVERED" ||
                            job.status === "RETURNED_TO_ORIGIN"
                              ? "success"
                              : job.status === "FAILED" ||
                                  job.status === "CANCELLED"
                                ? "danger"
                                : "accent"
                          }
                        >
                          {job.status}
                        </Badge>
                      </div>
                      <p className="mt-1 truncate text-xs text-[#737373]">
                        {job.origin_neighborhood ?? job.city} →{" "}
                        {job.destination_neighborhood ?? job.city}
                      </p>
                      <div className="mt-2 flex items-center justify-between text-xs">
                        <span className="font-semibold text-[#242424]">
                          Fee ₹{(job.delivery_fee_paise / 100).toFixed(0)}
                        </span>
                        <span className="text-[11px] font-medium text-[#737373]">
                          {getRequiredActionLabel(job)}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>

              {/* Right Column: Integrated Map, Route, Timeline, Handover & Incident Workspace */}
              {selectedJob && (
                <div className="min-w-0 space-y-5 lg:col-span-8">
                  <Card
                    title={`${selectedJob.job_code} • ${selectedJob.leg_type} LEG`}
                    subtitle={`Rental ID: ${selectedJob.rental_code} • Agreed Delivery Fee: ₹${(
                      selectedJob.delivery_fee_paise / 100
                    ).toFixed(0)}`}
                    headerExtra={
                      <Badge
                        tone={
                          selectedJob.status === "DELIVERED" ||
                          selectedJob.status === "RETURNED_TO_ORIGIN"
                            ? "success"
                            : selectedJob.status === "FAILED" ||
                                selectedJob.status === "CANCELLED"
                              ? "danger"
                              : "accent"
                        }
                      >
                        {selectedJob.status}
                      </Badge>
                    }
                  >
                    <StatusTimeline
                      steps={buildDeliverySteps(selectedJob)}
                      className="mb-4 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5"
                    />

                    {selectedJob.origin_address &&
                      selectedJob.destination_address && (
                        <div className="mb-4 grid gap-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs sm:grid-cols-2">
                          <div>
                            <p className="font-semibold uppercase tracking-wide text-[#737373]">
                              Pickup Location
                            </p>
                            <p className="mt-1 font-semibold text-[#242424]">
                              {selectedJob.origin_address}
                            </p>
                          </div>
                          <div>
                            <p className="font-semibold uppercase tracking-wide text-[#737373]">
                              Drop-off Destination
                            </p>
                            <p className="mt-1 font-semibold text-[#242424]">
                              {selectedJob.destination_address}
                            </p>
                          </div>
                        </div>
                      )}

                    {/* Integrated Live GPS + Route Map */}
                    <PartnerLiveGpsCard
                      job={selectedJob}
                      mapConfig={mapConfig}
                    />

                    {/* Primary Step Controls */}
                    <div className="mt-4 space-y-4 border-t border-[#EAEAEA] pt-4">
                      {selectedJob.status === "ACCEPTED" && (
                        <Button
                          variant="primary"
                          disabled={acting}
                          onClick={() =>
                            void runJobAction(
                              () => client.enRouteDeliveryPickup(selectedJob.id),
                              `En route to pickup for ${selectedJob.job_code}.`,
                            )
                          }
                        >
                          Arrive / En Route to Pickup
                        </Button>
                      )}

                      {selectedJob.status === "PARTNER_TO_PICKUP" && (() => {
                        const collectionType: HandoverType =
                          selectedJob.leg_type === "PICKUP"
                            ? "DELIVERY_PICKUP_COLLECTION"
                            : "DELIVERY_RETURN_COLLECTION";
                        const rec = (handoversByJob[selectedJob.id] ?? []).find(
                          (h) => h.handover_type === collectionType,
                        );
                        const key = `${selectedJob.id}:${collectionType}`;
                        return (
                          <HandoverVerificationCard
                            handoverTypeLabel={
                              selectedJob.leg_type === "PICKUP"
                                ? "Delivery Pickup Collection (Owner → Partner)"
                                : "Delivery Return Collection (Renter → Partner)"
                            }
                            referenceLabel={selectedJob.job_code}
                            viewerRole="RECEIVER"
                            recipientPartyLabel="Delivery Partner"
                            verifierPartyLabel={
                              selectedJob.leg_type === "PICKUP"
                                ? "Owner"
                                : "Renter"
                            }
                            status={rec?.status}
                            expiresAt={rec?.expires_at}
                            attemptCount={rec?.attempt_count}
                            maxAttempts={rec?.max_attempts}
                            verifiedAt={rec?.verified_at}
                            generatedCode={generatedCodes[key]}
                            loading={acting}
                            onRefreshStatus={() => void loadDeliveryData()}
                            onGenerate={() =>
                              void runJobAction(async () => {
                                const res = await client.generateHandoverCode({
                                  rental_id: selectedJob.rental_id,
                                  delivery_job_id: selectedJob.id,
                                  handover_type: collectionType,
                                });
                                setGeneratedCodes((prev) => ({
                                  ...prev,
                                  [key]: res.handover_code,
                                }));
                              }, `In-App Handover Code generated for ${selectedJob.job_code}.`)
                            }
                          />
                        );
                      })()}

                      {selectedJob.status === "ITEM_COLLECTED" && (
                        <Button
                          variant="primary"
                          disabled={acting}
                          onClick={() =>
                            void runJobAction(
                              () => client.markDeliveryInTransit(selectedJob.id),
                              `Job ${selectedJob.job_code} is now IN_TRANSIT.`,
                            )
                          }
                        >
                          Start Transit to Destination
                        </Button>
                      )}

                      {selectedJob.status === "IN_TRANSIT" && (() => {
                        const dropoffType: HandoverType =
                          selectedJob.leg_type === "PICKUP"
                            ? "DELIVERY_PICKUP_DROPOFF"
                            : "DELIVERY_RETURN_DROPOFF";
                        const rec = (handoversByJob[selectedJob.id] ?? []).find(
                          (h) => h.handover_type === dropoffType,
                        );
                        return (
                          <HandoverVerificationCard
                            handoverTypeLabel={
                              selectedJob.leg_type === "PICKUP"
                                ? "Delivery Drop-off (Partner → Renter)"
                                : "Delivery Return Drop-off (Partner → Owner)"
                            }
                            referenceLabel={selectedJob.job_code}
                            viewerRole="GIVER"
                            recipientPartyLabel={
                              selectedJob.leg_type === "PICKUP"
                                ? "Renter"
                                : "Owner"
                            }
                            verifierPartyLabel="Delivery Partner"
                            status={rec?.status}
                            expiresAt={rec?.expires_at}
                            attemptCount={rec?.attempt_count}
                            maxAttempts={rec?.max_attempts}
                            verifiedAt={rec?.verified_at}
                            loading={acting}
                            onRefreshStatus={() => void loadDeliveryData()}
                            onVerify={(code) =>
                              void runJobAction(
                                () =>
                                  client.verifyHandoverCode({
                                    rental_id: selectedJob.rental_id,
                                    delivery_job_id: selectedJob.id,
                                    handover_type: dropoffType,
                                    handover_code: code,
                                  }),
                                `Delivery drop-off verified for ${selectedJob.job_code}.`,
                              )
                            }
                          />
                        );
                      })()}

                      {ACTIVE_OR_ASSIGNED_STATUSES.has(selectedJob.status) && (
                        <div className="flex flex-wrap items-end gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8]/60 p-3">
                          <div className="min-w-[200px] flex-1">
                            <Input
                              label="Release / Exception Reason"
                              value={reasonInputs[selectedJob.id] ?? ""}
                              onChange={(e) =>
                                setReasonInputs((prev) => ({
                                  ...prev,
                                  [selectedJob.id]: e.target.value,
                                }))
                              }
                              placeholder="Reason (min 3 chars)"
                            />
                          </div>
                          {(selectedJob.status === "ACCEPTED" ||
                            selectedJob.status === "PARTNER_TO_PICKUP") && (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={acting}
                              onClick={() =>
                                void runJobAction(
                                  () =>
                                    client.rejectDeliveryJob(
                                      selectedJob.id,
                                      reasonInputs[selectedJob.id] ||
                                        "Released by partner",
                                    ),
                                  `Released ${selectedJob.job_code} back to pool.`,
                                )
                              }
                            >
                              Release Job
                            </Button>
                          )}
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={acting}
                            onClick={() =>
                              void runJobAction(
                                () =>
                                  client.failDeliveryJob(
                                    selectedJob.id,
                                    reasonInputs[selectedJob.id] ||
                                      "Delivery failed",
                                  ),
                                `Marked ${selectedJob.job_code} as FAILED.`,
                              )
                            }
                          >
                            Report Failure
                          </Button>
                        </div>
                      )}
                    </div>

                    {/* Transport Incident Evidence */}
                    <div className="mt-4 border-t border-[#EAEAEA] pt-4">
                      <p className="text-xs font-bold text-[#242424]">
                        Transport Incident Evidence (Partner-Only Scope)
                      </p>
                      <p className="mt-0.5 text-xs text-[#737373]">
                        Document transit damage observed during collection or
                        drop-off. Private Owner/Renter evidence stays restricted.
                      </p>
                      <div className="mt-2.5 flex flex-wrap items-end gap-2">
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                          onChange={(e) =>
                            setIncidentFiles((prev) => ({
                              ...prev,
                              [selectedJob.id]: e.target.files?.[0] ?? null,
                            }))
                          }
                          className="text-xs text-[#242424]"
                        />
                        <Input
                          label="Incident / Damage Note"
                          value={incidentNotes[selectedJob.id] ?? ""}
                          onChange={(e) =>
                            setIncidentNotes((prev) => ({
                              ...prev,
                              [selectedJob.id]: e.target.value,
                            }))
                          }
                          placeholder="Damage observed at collection..."
                        />
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={acting || !incidentFiles[selectedJob.id]}
                          onClick={() => {
                            const file = incidentFiles[selectedJob.id];
                            if (!file) return;
                            void runJobAction(async () => {
                              const isVideo = file.type.startsWith("video/");
                              const presigned =
                                await client.presignDeliveryJobEvidence(
                                  selectedJob.id,
                                  {
                                    stage:
                                      selectedJob.leg_type === "PICKUP"
                                        ? "PRE_HANDOVER"
                                        : "POST_RETURN",
                                    media_type: isVideo ? "VIDEO" : "IMAGE",
                                    filename: file.name,
                                    mime_type: file.type || "image/jpeg",
                                    file_size_bytes: file.size,
                                    captured_at: new Date().toISOString(),
                                    description:
                                      incidentNotes[selectedJob.id] || undefined,
                                    visible_defects_notes:
                                      incidentNotes[selectedJob.id] || undefined,
                                  },
                                );
                              try {
                                await client.uploadFileToPresignedUrl(
                                  presigned,
                                  file,
                                );
                              } catch (uploadErr) {
                                await client.confirmEvidenceUpload(
                                  presigned.evidence_id,
                                  { mark_failed: true },
                                );
                                throw uploadErr;
                              }
                              await client.confirmEvidenceUpload(
                                presigned.evidence_id,
                                {
                                  description:
                                    incidentNotes[selectedJob.id] || undefined,
                                  visible_defects_notes:
                                    incidentNotes[selectedJob.id] || undefined,
                                },
                              );
                              setIncidentFiles((prev) => ({
                                ...prev,
                                [selectedJob.id]: null,
                              }));
                              setIncidentNotes((prev) => ({
                                ...prev,
                                [selectedJob.id]: "",
                              }));
                            }, `Uploaded incident evidence for ${selectedJob.job_code}.`);
                          }}
                        >
                          Submit Incident Evidence
                        </Button>
                      </div>

                      {(jobEvidence[selectedJob.id] ?? []).length > 0 && (
                        <div className="mt-3 space-y-2">
                          {(jobEvidence[selectedJob.id] ?? []).map((ev) => (
                            <div
                              key={ev.id}
                              className="rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] p-2.5 text-xs"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-semibold text-[#242424]">
                                  {ev.safe_filename} ({ev.upload_status})
                                </span>
                                {ev.upload_status === "UPLOADED" && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() =>
                                      void client
                                        .getEvidenceDownloadUrl(ev.id)
                                        .then((res) =>
                                          setIncidentPreviews((prev) => ({
                                            ...prev,
                                            [ev.id]: res.download_url,
                                          })),
                                        )
                                    }
                                  >
                                    Preview
                                  </Button>
                                )}
                              </div>
                              {ev.description && (
                                <p className="mt-1 text-[#242424]">
                                  {ev.description}
                                </p>
                              )}
                              {incidentPreviews[ev.id] && (
                                <div className="mt-2">
                                  {ev.media_type === "VIDEO" ? (
                                    <video
                                      controls
                                      src={incidentPreviews[ev.id]}
                                      className="max-h-40 rounded border border-[#EAEAEA]"
                                    />
                                  ) : (
                                    // eslint-disable-next-line @next/next/no-img-element
                                    <img
                                      src={incidentPreviews[ev.id]}
                                      alt={ev.safe_filename}
                                      className="max-h-40 rounded border border-[#EAEAEA]"
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {selectedJob.events.length > 0 && (
                      <div className="mt-4 space-y-1 border-t border-[#EAEAEA] pt-3 text-xs text-[#737373]">
                        <p className="font-semibold uppercase tracking-wider text-[#242424]">
                          Job Event History
                        </p>
                        {selectedJob.events.map((ev) => (
                          <div key={ev.id} className="flex justify-between">
                            <span>
                              {ev.event_type}
                              {ev.to_status ? ` → ${ev.to_status}` : ""}
                            </span>
                            <span>
                              {new Date(ev.created_at).toLocaleString()}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </Card>

                  <DeliveryChatPanel
                    client={client}
                    jobId={selectedJob.id}
                    currentUserId={user.id}
                    title={`Live Dispatch Chat • ${selectedJob.job_code}`}
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Completed History & Recorded Fees Table */}
      {isApproved && tab === "HISTORY" && (
        <DataTable
          rows={filteredHistory}
          getRowKey={(j) => j.id}
          searchValue={historySearch}
          onSearchChange={setHistorySearch}
          searchPlaceholder="Search job code, rental ID, or city..."
          emptyTitle="No Completed or Ended Jobs Yet"
          emptyDescription="Completed delivery legs and recorded delivery fees appear here."
          columns={[
            {
              key: "job_code",
              header: "Job Reference",
              sortValue: (j) => j.job_code,
              render: (j) => (
                <div>
                  <span className="font-mono font-bold text-[#242424]">
                    {j.job_code}
                  </span>
                  <p className="text-[11px] text-[#737373]">{j.leg_type} LEG</p>
                </div>
              ),
            },
            {
              key: "rental_code",
              header: "Rental ID",
              sortValue: (j) => j.rental_code,
              render: (j) => (
                <span className="font-mono text-[#242424]">
                  {j.rental_code}
                </span>
              ),
            },
            {
              key: "route",
              header: "Route",
              render: (j) => (
                <span className="text-[#737373]">
                  {j.origin_neighborhood ?? j.city} →{" "}
                  {j.destination_neighborhood ?? j.city}
                </span>
              ),
            },
            {
              key: "fee",
              header: "Delivery Fee",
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
                      : "danger"
                  }
                >
                  {j.status}
                </Badge>
              ),
            },
          ]}
        />
      )}

      {/* TAB 4: Profile & Areas */}
      {tab === "PROFILE" && (
        <div className="space-y-6">
          <Card
            title="Vehicle & Service Area Settings"
            subtitle="Operational details for dispatch matching"
          >
            <form onSubmit={handleSaveProfile} className="grid gap-4 md:grid-cols-2">
              <Input
                label="Vehicle Type"
                value={vehicleType}
                onChange={(e) => setVehicleType(e.target.value)}
                required
              />
              <Input
                label="Vehicle Details"
                value={vehicleDetails}
                onChange={(e) => setVehicleDetails(e.target.value)}
              />
              <Input
                label="Service Area"
                value={serviceArea}
                onChange={(e) => setServiceArea(e.target.value)}
                required
              />
              <Input
                label="Contact Phone"
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
              />
              <Input
                label="License Number"
                value={licenseNumber}
                onChange={(e) => setLicenseNumber(e.target.value)}
              />
              <Input
                label="Verification Doc Ref"
                value={verificationDocRef}
                onChange={(e) => setVerificationDocRef(e.target.value)}
              />
              <div className="md:col-span-2">
                <Button type="submit" variant="primary" disabled={saving}>
                  {saving ? "Saving..." : "Update Partner Profile"}
                </Button>
              </div>
            </form>
          </Card>
          <PartnerTrustPanel />
        </div>
      )}
    </div>
  );
}
