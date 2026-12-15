"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  HandoverVerificationCard,
  Input,
  ProtectedAuthShell,
  useAuth,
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

                <PartnerLiveGpsCard job={job} mapConfig={mapConfig} />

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

                  {job.status === "PARTNER_TO_PICKUP" && (() => {
                    const collectionType: HandoverType =
                      job.leg_type === "PICKUP"
                        ? "DELIVERY_PICKUP_COLLECTION"
                        : "DELIVERY_RETURN_COLLECTION";
                    const rec = (handoversByJob[job.id] ?? []).find(
                      (h) => h.handover_type === collectionType,
                    );
                    const key = `${job.id}:${collectionType}`;
                    return (
                      <div className="w-full">
                        <HandoverVerificationCard
                          handoverTypeLabel={
                            job.leg_type === "PICKUP"
                              ? "Delivery Pickup Collection (Owner → Partner)"
                              : "Delivery Return Collection (Renter → Partner)"
                          }
                          referenceLabel={job.job_code}
                          viewerRole="RECEIVER"
                          recipientPartyLabel="Delivery Partner"
                          verifierPartyLabel={
                            job.leg_type === "PICKUP" ? "Owner" : "Renter"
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
                                rental_id: job.rental_id,
                                delivery_job_id: job.id,
                                handover_type: collectionType,
                              });
                              setGeneratedCodes((prev) => ({
                                ...prev,
                                [key]: res.handover_code,
                              }));
                            }, `In-App Handover Code generated for ${job.job_code}. Show it to the ${job.leg_type === "PICKUP" ? "Owner" : "Renter"} to enter in their app.`)
                          }
                        />
                      </div>
                    );
                  })()}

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

                  {job.status === "IN_TRANSIT" && (() => {
                    const dropoffType: HandoverType =
                      job.leg_type === "PICKUP"
                        ? "DELIVERY_PICKUP_DROPOFF"
                        : "DELIVERY_RETURN_DROPOFF";
                    const rec = (handoversByJob[job.id] ?? []).find(
                      (h) => h.handover_type === dropoffType,
                    );
                    return (
                      <div className="w-full">
                        <HandoverVerificationCard
                          handoverTypeLabel={
                            job.leg_type === "PICKUP"
                              ? "Delivery Drop-off (Partner → Renter)"
                              : "Delivery Return Drop-off (Partner → Owner)"
                          }
                          referenceLabel={job.job_code}
                          viewerRole="GIVER"
                          recipientPartyLabel={
                            job.leg_type === "PICKUP" ? "Renter" : "Owner"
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
                                  rental_id: job.rental_id,
                                  delivery_job_id: job.id,
                                  handover_type: dropoffType,
                                  handover_code: code,
                                }),
                              `Delivery drop-off verified and completed for ${job.job_code}.`,
                            )
                          }
                        />
                      </div>
                    );
                  })()}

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

                <div className="mt-4 border-t border-[#DCE1E5] pt-3">
                  <p className="text-xs font-semibold text-[#172B40]">
                    Transport Incident Evidence (Partner-Only Scope)
                  </p>
                  <p className="mt-0.5 text-xs text-[#5C6873]">
                    Report damage noticed during collection or delivery. Private
                    Owner/Renter evidence and disputes remain restricted.
                  </p>
                  <div className="mt-2 flex flex-wrap items-end gap-2">
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                      onChange={(e) =>
                        setIncidentFiles((prev) => ({
                          ...prev,
                          [job.id]: e.target.files?.[0] ?? null,
                        }))
                      }
                      className="text-xs text-[#252B32]"
                    />
                    <Input
                      label="Incident / Damage Description"
                      value={incidentNotes[job.id] ?? ""}
                      onChange={(e) =>
                        setIncidentNotes((prev) => ({
                          ...prev,
                          [job.id]: e.target.value,
                        }))
                      }
                      placeholder="Notice at pickup / drop-off"
                    />
                    <Button
                      variant="outline"
                      disabled={acting || !incidentFiles[job.id]}
                      onClick={() => {
                        const file = incidentFiles[job.id];
                        if (!file) return;
                        void runJobAction(async () => {
                          const isVideo = file.type.startsWith("video/");
                          const presigned =
                            await client.presignDeliveryJobEvidence(job.id, {
                              stage:
                                job.leg_type === "PICKUP"
                                  ? "PRE_HANDOVER"
                                  : "POST_RETURN",
                              media_type: isVideo ? "VIDEO" : "IMAGE",
                              filename: file.name,
                              mime_type: file.type || "image/jpeg",
                              file_size_bytes: file.size,
                              captured_at: new Date().toISOString(),
                              description: incidentNotes[job.id] || undefined,
                              visible_defects_notes:
                                incidentNotes[job.id] || undefined,
                            });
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
                              description: incidentNotes[job.id] || undefined,
                              visible_defects_notes:
                                incidentNotes[job.id] || undefined,
                            },
                          );
                          setIncidentFiles((prev) => ({
                            ...prev,
                            [job.id]: null,
                          }));
                          setIncidentNotes((prev) => ({
                            ...prev,
                            [job.id]: "",
                          }));
                        }, `Uploaded incident evidence for ${job.job_code}.`);
                      }}
                    >
                      Submit Incident Evidence
                    </Button>
                  </div>
                  {(jobEvidence[job.id] ?? []).length > 0 && (
                    <div className="mt-2 space-y-2">
                      {(jobEvidence[job.id] ?? []).map((ev) => (
                        <div
                          key={ev.id}
                          className="rounded border border-[#DCE1E5] bg-[#F2F4F5] p-2 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#172B40]">
                              {ev.safe_filename} ({ev.upload_status})
                            </span>
                            {ev.upload_status === "UPLOADED" && (
                              <Button
                                variant="outline"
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
                            <p className="mt-1 text-[#34495E]">
                              {ev.description}
                            </p>
                          )}
                          {incidentPreviews[ev.id] && (
                            <div className="mt-2">
                              {ev.media_type === "VIDEO" ? (
                                <video
                                  controls
                                  src={incidentPreviews[ev.id]}
                                  className="max-h-40 rounded border border-[#DCE1E5]"
                                />
                              ) : (
                                // eslint-disable-next-line @next/next/no-img-element
                                <img
                                  src={incidentPreviews[ev.id]}
                                  alt={ev.safe_filename}
                                  className="max-h-40 rounded border border-[#DCE1E5]"
                                />
                              )}
                            </div>
                          )}
                        </div>
                      ))}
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
