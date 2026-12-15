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
import type { DeliveryJob, DeliveryPartnerSummary } from "@anytime/shared-types";

type DeliveryTab = "AVAILABLE" | "MY_JOBS" | "PROFILE";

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
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  const [otpInputs, setOtpInputs] = useState<Record<string, string>>({});
  const [reasonInputs, setReasonInputs] = useState<Record<string, string>>({});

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

  if (!user) return null;

  const partner = user.delivery_partner_profile;
  const approvalTone =
    partner?.approval_status === "APPROVED"
      ? "success"
      : partner?.approval_status === "PENDING"
        ? "accent"
        : "neutral";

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

  return (
    <div className="space-y-6">
      <Card
        title="Partner Status & Availability"
        subtitle={`Account: ${user.email} • Service Area: ${
          partner?.service_area ?? "N/A"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={approvalTone}>
              STATUS: {partner?.approval_status ?? "UNKNOWN"}
            </Badge>
            <Badge tone={partner?.is_available ? "success" : "neutral"}>
              AVAILABILITY: {partner?.is_available ? "ONLINE" : "OFFLINE"}
            </Badge>
          </div>
          <Button
            variant="outline"
            disabled={acting}
            onClick={() => void toggleAvailability()}
          >
            {partner?.is_available ? "Go Offline" : "Go Online"}
          </Button>
        </div>
        {partner?.rejection_reason && (
          <Alert tone="error" className="mt-3">
            Note from Admin: {partner.rejection_reason}
          </Alert>
        )}
      </Card>

      {isApproved && summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <Card title="Available">
            <p className="text-xl font-bold text-[#172B40]">
              {summary.available_jobs_count}
            </p>
          </Card>
          <Card title="Assigned">
            <p className="text-xl font-bold text-[#172B40]">
              {summary.assigned_jobs_count}
            </p>
          </Card>
          <Card title="Active">
            <p className="text-xl font-bold text-[#D99A36]">
              {summary.active_jobs_count}
            </p>
          </Card>
          <Card title="Completed">
            <p className="text-xl font-bold text-[#1E7E4E]">
              {summary.completed_jobs_count}
            </p>
          </Card>
          <Card title="Failed / Cancelled">
            <p className="text-xl font-bold text-[#34495E]">
              {summary.cancelled_or_failed_jobs_count}
            </p>
          </Card>
          <Card title="Recorded Fees">
            <p className="text-xl font-bold text-[#172B40]">
              ₹{(summary.recorded_completed_fees_paise / 100).toFixed(0)}
            </p>
          </Card>
        </div>
      )}

      <nav className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE1E5] pb-4">
        <div className="flex flex-wrap gap-2">
          <Button
            variant={tab === "AVAILABLE" ? "primary" : "outline"}
            onClick={() => setTab("AVAILABLE")}
          >
            Available Jobs
          </Button>
          <Button
            variant={tab === "MY_JOBS" ? "primary" : "outline"}
            onClick={() => setTab("MY_JOBS")}
          >
            My Jobs ({myJobs.length})
          </Button>
          <Button
            variant={tab === "PROFILE" ? "primary" : "outline"}
            onClick={() => setTab("PROFILE")}
          >
            Profile & Service Area
          </Button>
        </div>
        <Button variant="outline" onClick={() => void loadDeliveryData()}>
          Refresh
        </Button>
      </nav>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {!isApproved && tab !== "PROFILE" && (
        <Card title="Approval Required">
          <p className="text-sm text-[#34495E]">
            Only APPROVED partners can view and accept delivery jobs. Keep your
            profile and verification reference updated while Admin reviews your
            application.
          </p>
        </Card>
      )}

      {isApproved && tab === "AVAILABLE" && (
        <div className="space-y-4">
          {loading ? (
            <Card title="Loading available jobs">
              <p className="text-sm text-[#5C6873]">Checking dispatch queue...</p>
            </Card>
          ) : !partner?.is_available ? (
            <Card title="You are Offline">
              <p className="text-sm text-[#5C6873]">
                Switch availability ON to see open jobs in {partner?.service_area}.
              </p>
            </Card>
          ) : availableJobs.length === 0 ? (
            <Card title="No Open Jobs in Your Service Area">
              <p className="text-sm text-[#5C6873]">
                No pending {partner?.service_area} delivery legs are currently
                ready for acceptance.
              </p>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {availableJobs.map((job) => (
                <Card
                  key={job.id}
                  title={`${job.job_code} • ${job.leg_type} LEG`}
                  subtitle={`Rental ID: ${job.rental_code} • ${job.city}`}
                >
                  <p className="text-lg font-bold text-[#172B40]">
                    Fee: ₹{(job.delivery_fee_paise / 100).toFixed(0)}
                  </p>
                  <p className="mt-1 text-xs text-[#5C6873]">
                    Route: {job.origin_neighborhood ?? job.city} →{" "}
                    {job.destination_neighborhood ?? job.city}
                    {job.estimated_distance_km !== null &&
                    job.estimated_distance_km !== undefined
                      ? ` (~${job.estimated_distance_km} km)`
                      : ""}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Badge tone="accent">{job.status}</Badge>
                  </div>
                  <div className="mt-4 flex gap-2">
                    <Button
                      variant="accent"
                      disabled={acting}
                      onClick={() =>
                        void runJobAction(
                          () => client.acceptDeliveryJob(job.id),
                          `Accepted job ${job.job_code}.`,
                        )
                      }
                    >
                      Accept Job
                    </Button>
                    {job.status === "OFFERED" && (
                      <Button
                        variant="outline"
                        disabled={acting}
                        onClick={() =>
                          void runJobAction(
                            () =>
                              client.rejectDeliveryJob(
                                job.id,
                                "Unavailable right now",
                              ),
                            `Rejected offer ${job.job_code}.`,
                          )
                        }
                      >
                        Decline
                      </Button>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {isApproved && tab === "MY_JOBS" && (
        <div className="space-y-4">
          {myJobs.length === 0 ? (
            <Card title="No Assigned Jobs">
              <p className="text-sm text-[#5C6873]">
                Accept an available job to start collection and delivery.
              </p>
            </Card>
          ) : (
            myJobs.map((job) => (
              <Card
                key={job.id}
                title={`${job.job_code} (${job.leg_type})`}
                subtitle={`Rental ID: ${job.rental_code} • Fee: ₹${(
                  job.delivery_fee_paise / 100
                ).toFixed(0)}`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    tone={
                      job.status === "DELIVERED" ||
                      job.status === "RETURNED_TO_ORIGIN"
                        ? "success"
                        : job.status === "FAILED" || job.status === "CANCELLED"
                          ? "neutral"
                          : "accent"
                    }
                  >
                    {job.status}
                  </Badge>
                </div>

                {job.origin_address && job.destination_address && (
                  <div className="mt-3 rounded bg-[#F2F4F5] p-3 text-xs text-[#252B32]">
                    <p>
                      <strong>Pickup:</strong> {job.origin_address}
                    </p>
                    <p className="mt-1">
                      <strong>Dropoff:</strong> {job.destination_address}
                    </p>
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-end gap-3">
                  {job.status === "ACCEPTED" && (
                    <Button
                      variant="primary"
                      disabled={acting}
                      onClick={() =>
                        void runJobAction(
                          () => client.enRouteDeliveryPickup(job.id),
                          `En route to pickup for ${job.job_code}.`,
                        )
                      }
                    >
                      Arrive / En Route to Pickup
                    </Button>
                  )}

                  {job.status === "PARTNER_TO_PICKUP" && (
                    <div className="flex flex-wrap items-end gap-2">
                      <Input
                        label="Collection OTP (from Sender)"
                        value={otpInputs[job.id] ?? ""}
                        onChange={(e) =>
                          setOtpInputs((prev) => ({
                            ...prev,
                            [job.id]: e.target.value,
                          }))
                        }
                        placeholder="6-digit OTP"
                      />
                      <Button
                        variant="accent"
                        disabled={acting || !(otpInputs[job.id] ?? "").trim()}
                        onClick={() =>
                          void runJobAction(
                            () =>
                              client.verifyDeliveryCollectionOtp(
                                job.id,
                                otpInputs[job.id] ?? "",
                              ),
                            `Collection verified for ${job.job_code}.`,
                          )
                        }
                      >
                        Verify Collection
                      </Button>
                    </div>
                  )}

                  {job.status === "ITEM_COLLECTED" && (
                    <Button
                      variant="primary"
                      disabled={acting}
                      onClick={() =>
                        void runJobAction(
                          () => client.markDeliveryInTransit(job.id),
                          `Job ${job.job_code} is now IN_TRANSIT.`,
                        )
                      }
                    >
                      Start Transit
                    </Button>
                  )}

                  {job.status === "IN_TRANSIT" && (
                    <div className="flex flex-wrap items-end gap-2">
                      <Input
                        label="Delivery OTP (from Recipient)"
                        value={otpInputs[job.id] ?? ""}
                        onChange={(e) =>
                          setOtpInputs((prev) => ({
                            ...prev,
                            [job.id]: e.target.value,
                          }))
                        }
                        placeholder="6-digit OTP"
                      />
                      <Button
                        variant="accent"
                        disabled={acting || !(otpInputs[job.id] ?? "").trim()}
                        onClick={() =>
                          void runJobAction(
                            () =>
                              client.verifyDeliveryCompletionOtp(
                                job.id,
                                otpInputs[job.id] ?? "",
                              ),
                            `Delivery verified and completed for ${job.job_code}.`,
                          )
                        }
                      >
                        Verify Delivery Completion
                      </Button>
                    </div>
                  )}

                  {(job.status === "ACCEPTED" ||
                    job.status === "PARTNER_TO_PICKUP" ||
                    job.status === "ITEM_COLLECTED" ||
                    job.status === "IN_TRANSIT") && (
                    <div className="flex flex-wrap items-end gap-2">
                      <Input
                        label="Release / Fail Reason"
                        value={reasonInputs[job.id] ?? ""}
                        onChange={(e) =>
                          setReasonInputs((prev) => ({
                            ...prev,
                            [job.id]: e.target.value,
                          }))
                        }
                        placeholder="Reason (min 3 chars)"
                      />
                      {(job.status === "ACCEPTED" ||
                        job.status === "PARTNER_TO_PICKUP") && (
                        <Button
                          variant="outline"
                          disabled={acting}
                          onClick={() =>
                            void runJobAction(
                              () =>
                                client.rejectDeliveryJob(
                                  job.id,
                                  reasonInputs[job.id] || "Released by partner",
                                ),
                              `Released ${job.job_code} back to pool.`,
                            )
                          }
                        >
                          Release Job
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        disabled={acting}
                        onClick={() =>
                          void runJobAction(
                            () =>
                              client.failDeliveryJob(
                                job.id,
                                reasonInputs[job.id] || "Delivery failed",
                              ),
                            `Marked ${job.job_code} as FAILED.`,
                          )
                        }
                      >
                        Report Failure
                      </Button>
                    </div>
                  )}
                </div>

                {job.events.length > 0 && (
                  <div className="mt-4 space-y-1 border-t border-[#F2F4F5] pt-3 text-xs text-[#5C6873]">
                    {job.events.map((ev) => (
                      <div key={ev.id} className="flex justify-between">
                        <span>
                          {ev.event_type}
                          {ev.to_status ? ` → ${ev.to_status}` : ""}
                        </span>
                        <span>{new Date(ev.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "PROFILE" && (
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
      )}
    </div>
  );
}
