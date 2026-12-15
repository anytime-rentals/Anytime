"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  HandoverVerificationCard,
  Input,
  useAuth,
} from "@anytime/design-system";
import type {
  DeliveryJob,
  HandoverType,
  HandoverVerificationSummary,
  MapRuntimeConfig,
  RentalAgreement,
  RentalPassTokenResponse,
} from "@anytime/shared-types";
import { EvidenceDisputesPanel } from "./EvidenceDisputesPanel";
import { LiveDeliveryTrackingCard } from "./LiveDeliveryTrackingCard";

export interface RentalsPanelProps {
  initialRentalId?: string | null;
}

export function RentalsPanel({ initialRentalId }: RentalsPanelProps) {
  const { user, client } = useAuth();
  const [roleFilter, setRoleFilter] = useState<"all" | "owner" | "renter">(
    user?.active_role === "OWNER" ? "owner" : "renter",
  );
  const [rentals, setRentals] = useState<RentalAgreement[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(
    initialRentalId ?? null,
  );
  const [passInfo, setPassInfo] = useState<RentalPassTokenResponse | null>(
    null,
  );
  const [passError, setPassError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  const [handovers, setHandovers] = useState<HandoverVerificationSummary[]>([]);
  const [generatedCodes, setGeneratedCodes] = useState<Record<string, string>>(
    {},
  );
  const [deliveryJobs, setDeliveryJobs] = useState<DeliveryJob[]>([]);
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [complaintInputs, setComplaintInputs] = useState<Record<string, string>>(
    {},
  );

  const loadRentals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await client.listRentals(roleFilter);
      setRentals(list);
      setSelectedId((prev) => {
        if (initialRentalId && list.some((r) => r.id === initialRentalId)) {
          return initialRentalId;
        }
        if (prev && list.some((r) => r.id === prev)) return prev;
        return list[0]?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load rentals.");
    } finally {
      setLoading(false);
    }
  }, [client, initialRentalId, roleFilter]);

  useEffect(() => {
    void loadRentals();
  }, [loadRentals]);

  useEffect(() => {
    if (!user) return;
    setRoleFilter(user.active_role === "OWNER" ? "owner" : "renter");
  }, [user?.active_role, user]);

  const selected =
    rentals.find((r) => r.id === selectedId) ?? rentals[0] ?? null;

  const loadPass = useCallback(async () => {
    if (!selected) {
      setPassInfo(null);
      return;
    }
    setPassError(null);
    try {
      const p = await client.getRentalPass(selected.id);
      setPassInfo(p);
    } catch (err) {
      setPassInfo(null);
      setPassError(
        err instanceof Error ? err.message : "Rental Pass unavailable.",
      );
    }
  }, [client, selected]);

  useEffect(() => {
    void loadPass();
  }, [loadPass]);

  const loadDeliveryJobs = useCallback(async () => {
    if (!selected) {
      setDeliveryJobs([]);
      return;
    }
    if (selected.pickup_mode === "SELF" && selected.return_mode === "SELF") {
      setDeliveryJobs([]);
      return;
    }
    try {
      const jobs = await client.getRentalDeliveryJobs(selected.id);
      setDeliveryJobs(jobs);
    } catch {
      setDeliveryJobs([]);
    }
  }, [client, selected]);

  const loadHandovers = useCallback(async () => {
    if (!selected) {
      setHandovers([]);
      return;
    }
    try {
      const list = await client.getRentalHandovers(selected.id);
      setHandovers(list);
    } catch {
      setHandovers([]);
    }
  }, [client, selected]);

  useEffect(() => {
    void loadDeliveryJobs();
    void loadHandovers();
  }, [loadDeliveryJobs, loadHandovers]);

  useEffect(() => {
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client]);

  if (!user) return null;

  const isOwner = selected?.owner_id === user.id;
  const isRenter = selected?.renter_id === user.id;
  const activePassToken = passInfo?.rental_pass_token ?? "";

  async function handleVerifyPass() {
    if (!selected || !activePassToken) return;
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      const res = await client.verifyRentalPass(selected.id, activePassToken);
      setNotice(
        `Rental Pass verified for ${res.rental_code} at ${new Date(
          res.verified_at,
        ).toLocaleTimeString()}.`,
      );
      await loadRentals();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Pass verification failed.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleRotatePass() {
    if (!selected) return;
    setActing(true);
    setError(null);
    try {
      const rotated = await client.rotateRentalPass(selected.id);
      setPassInfo(rotated);
      setNotice("Rental Pass rotated; previous token invalidated.");
      await loadRentals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rotate pass.");
    } finally {
      setActing(false);
    }
  }

  async function handleCancelRental() {
    if (!selected) return;
    setActing(true);
    setError(null);
    try {
      await client.cancelRental(selected.id, "Cancelled before fulfilment");
      setNotice("Rental cancelled and availability dates released.");
      await loadRentals();
      await loadPass();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel rental.");
    } finally {
      setActing(false);
    }
  }

  async function handleGenerateHandover(
    handoverType: HandoverType,
    deliveryJobId?: string,
    passToken?: string,
  ) {
    if (!selected) return;
    setActing(true);
    setError(null);
    setNotice(null);
    const key = deliveryJobId ? `${deliveryJobId}:${handoverType}` : handoverType;
    try {
      const res = await client.generateHandoverCode({
        rental_id: selected.id,
        delivery_job_id: deliveryJobId,
        handover_type: handoverType,
        rental_pass_token: passToken || undefined,
      });
      setGeneratedCodes((prev) => ({
        ...prev,
        [key]: res.handover_code,
      }));
      setNotice(
        `In-App Handover Code generated for ${handoverType}. Valid for 5 minutes.`,
      );
      await Promise.all([loadRentals(), loadDeliveryJobs(), loadHandovers()]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to generate handover code.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleVerifyHandover(
    handoverType: HandoverType,
    handoverCode: string,
    deliveryJobId?: string,
    passToken?: string,
  ) {
    if (!selected) return;
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      await client.verifyHandoverCode({
        rental_id: selected.id,
        delivery_job_id: deliveryJobId,
        handover_type: handoverType,
        handover_code: handoverCode,
        rental_pass_token: passToken || undefined,
      });
      setNotice(`Handover ${handoverType} verified successfully.`);
      await Promise.all([loadRentals(), loadDeliveryJobs(), loadHandovers()]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Handover verification failed.",
      );
      await loadHandovers();
    } finally {
      setActing(false);
    }
  }

  function latestHandoverFor(
    handoverType: HandoverType,
    deliveryJobId?: string,
  ): HandoverVerificationSummary | undefined {
    return handovers.find(
      (h) =>
        h.handover_type === handoverType &&
        (deliveryJobId ? h.delivery_job_id === deliveryJobId : !h.delivery_job_id),
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          <Button
            variant={roleFilter === "owner" ? "primary" : "outline"}
            onClick={() => setRoleFilter("owner")}
          >
            As Owner
          </Button>
          <Button
            variant={roleFilter === "renter" ? "primary" : "outline"}
            onClick={() => setRoleFilter("renter")}
          >
            As Renter
          </Button>
          <Button
            variant={roleFilter === "all" ? "primary" : "outline"}
            onClick={() => setRoleFilter("all")}
          >
            All Rentals
          </Button>
        </div>
        <Button variant="outline" onClick={() => void loadRentals()}>
          Refresh
        </Button>
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <Card title="Loading rentals">
          <p className="text-sm text-[#5C6873]">Fetching confirmed rentals...</p>
        </Card>
      ) : rentals.length === 0 ? (
        <Card title="No Confirmed Rentals Yet">
          <p className="text-sm text-[#5C6873]">
            Accept a rental request or counter-offer in Negotiations to create a
            confirmed Rental ID and Rental Pass.
          </p>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3">
            {rentals.map((rental) => (
              <Card
                key={rental.id}
                title={rental.rental_code}
                subtitle={rental.item_title_snapshot}
                className={
                  selected?.id === rental.id ? "ring-2 ring-[#D99A36]" : ""
                }
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge
                    tone={
                      rental.status === "ACTIVE" ||
                      rental.status === "RETURNED"
                        ? "success"
                        : rental.status === "CANCELLED"
                          ? "neutral"
                          : "accent"
                    }
                  >
                    {rental.status}
                  </Badge>
                  <Button
                    variant="outline"
                    onClick={() => setSelectedId(rental.id)}
                  >
                    Manage
                  </Button>
                </div>
              </Card>
            ))}
          </div>

          {selected && (
            <div className="space-y-4 lg:col-span-2">
              <Card
                title={`Rental ${selected.rental_code}`}
                subtitle={`${selected.item_title_snapshot} • Owner: ${selected.owner_name} • Renter: ${selected.renter_name}`}
              >
                <div className="grid gap-2 text-sm text-[#252B32] sm:grid-cols-2">
                  <p>
                    Agreed Rate: ₹
                    {(selected.agreed_daily_rate_paise / 100).toFixed(0)}/day
                  </p>
                  <p>
                    Total Rental: ₹
                    {(selected.agreed_total_rental_paise / 100).toFixed(0)}
                  </p>
                  <p>
                    Security Deposit: ₹
                    {(selected.agreed_deposit_paise / 100).toFixed(0)}
                  </p>
                  <p>Status: {selected.status}</p>
                  <p className="sm:col-span-2 text-xs text-[#5C6873]">
                    Window: {new Date(selected.start_at).toLocaleString()} →{" "}
                    {new Date(selected.end_at).toLocaleString()}
                  </p>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Badge tone="primary">
                    Pickup: {selected.pickup_mode}
                    {selected.pickup_mode === "DELIVERY"
                      ? ` (Fee: ₹${(
                          selected.agreed_pickup_delivery_fee_paise / 100
                        ).toFixed(0)})`
                      : ""}
                  </Badge>
                  <Badge tone="primary">
                    Return: {selected.return_mode}
                    {selected.return_mode === "DELIVERY"
                      ? ` (Fee: ₹${(
                          selected.agreed_return_delivery_fee_paise / 100
                        ).toFixed(0)})`
                      : ""}
                  </Badge>
                </div>

                {(selected.status === "CONFIRMED" ||
                  selected.status === "PICKUP_PENDING") && (
                  <div className="mt-4 border-t border-[#F2F4F5] pt-4">
                    <Button
                      variant="outline"
                      disabled={acting}
                      onClick={() => void handleCancelRental()}
                    >
                      Cancel Rental & Release Dates
                    </Button>
                  </div>
                )}
              </Card>

              <Card
                title="Rental Pass"
                subtitle="Cryptographically bound to your Rental ID — participant access only"
              >
                {passInfo ? (
                  <div className="space-y-3">
                    <div className="rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 font-mono text-xs text-[#172B40] break-all">
                      {passInfo.rental_pass_token}
                    </div>
                    <p className="text-xs text-[#5C6873]">
                      Expires: {new Date(passInfo.expires_at).toLocaleString()}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="outline"
                        disabled={acting}
                        onClick={() => void handleVerifyPass()}
                      >
                        Verify Pass
                      </Button>
                      <Button
                        variant="outline"
                        disabled={acting}
                        onClick={() => void handleRotatePass()}
                      >
                        Rotate Pass
                      </Button>
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-[#5C6873]">
                    {passError ?? "No active pass."}
                  </p>
                )}
              </Card>

              <Card
                title="Fulfillment & In-App Handover Verification"
                subtitle="Independent pickup and return execution with 6-digit In-App Handover Codes"
              >
                <div className="space-y-4">
                  {deliveryJobs.map((job) => {
                    const isSender =
                      (job.leg_type === "PICKUP" && isOwner) ||
                      (job.leg_type === "RETURN" && isRenter);
                    const isRecipient =
                      (job.leg_type === "PICKUP" && isRenter) ||
                      (job.leg_type === "RETURN" && isOwner);
                    const collectionType: HandoverType =
                      job.leg_type === "PICKUP"
                        ? "DELIVERY_PICKUP_COLLECTION"
                        : "DELIVERY_RETURN_COLLECTION";
                    const dropoffType: HandoverType =
                      job.leg_type === "PICKUP"
                        ? "DELIVERY_PICKUP_DROPOFF"
                        : "DELIVERY_RETURN_DROPOFF";
                    const collectionRecord = latestHandoverFor(
                      collectionType,
                      job.id,
                    );
                    const dropoffRecord = latestHandoverFor(
                      dropoffType,
                      job.id,
                    );
                    const dropoffKey = `${job.id}:${dropoffType}`;
                    return (
                      <div
                        key={job.id}
                        className="rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 text-sm"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-[#172B40]">
                            {job.leg_type} Delivery ({job.job_code})
                          </span>
                          <Badge
                            tone={
                              job.status === "DELIVERED" ||
                              job.status === "RETURNED_TO_ORIGIN"
                                ? "success"
                                : job.status === "FAILED" ||
                                    job.status === "CANCELLED"
                                  ? "neutral"
                                  : "accent"
                            }
                          >
                            {job.status}
                          </Badge>
                        </div>
                        <p className="mt-1 text-xs text-[#34495E]">
                          Delivery Fee: ₹
                          {(job.delivery_fee_paise / 100).toFixed(0)}
                          {job.assigned_partner
                            ? ` • Courier: ${job.assigned_partner.display_name} (${job.assigned_partner.vehicle_type})`
                            : " • Awaiting eligible partner"}
                        </p>
                        {job.failure_reason && (
                          <p className="mt-1 text-xs text-[#B9382C]">
                            Failure Note: {job.failure_reason}
                          </p>
                        )}
                        <LiveDeliveryTrackingCard
                          job={job}
                          tileUrl={mapConfig?.map_tile_url}
                          attribution={mapConfig?.map_attribution}
                        />
                        {isSender && job.status === "PARTNER_TO_PICKUP" && (
                          <div className="mt-3">
                            <HandoverVerificationCard
                              handoverTypeLabel={
                                job.leg_type === "PICKUP"
                                  ? "Delivery Pickup Collection (Owner → Partner)"
                                  : "Delivery Return Collection (Renter → Partner)"
                              }
                              referenceLabel={job.job_code}
                              viewerRole="GIVER"
                              recipientPartyLabel="Delivery Partner"
                              verifierPartyLabel={
                                job.leg_type === "PICKUP" ? "Owner" : "Renter"
                              }
                              status={collectionRecord?.status}
                              expiresAt={collectionRecord?.expires_at}
                              attemptCount={collectionRecord?.attempt_count}
                              maxAttempts={collectionRecord?.max_attempts}
                              verifiedAt={collectionRecord?.verified_at}
                              loading={acting}
                              onRefreshStatus={() => void loadHandovers()}
                              onVerify={(code) =>
                                void handleVerifyHandover(
                                  collectionType,
                                  code,
                                  job.id,
                                )
                              }
                            />
                          </div>
                        )}
                        {isRecipient &&
                          (job.status === "ITEM_COLLECTED" ||
                            job.status === "IN_TRANSIT") && (
                            <div className="mt-3">
                              <HandoverVerificationCard
                                handoverTypeLabel={
                                  job.leg_type === "PICKUP"
                                    ? "Delivery Drop-off (Partner → Renter)"
                                    : "Delivery Return Drop-off (Partner → Owner)"
                                }
                                referenceLabel={job.job_code}
                                viewerRole="RECEIVER"
                                recipientPartyLabel={
                                  job.leg_type === "PICKUP" ? "Renter" : "Owner"
                                }
                                verifierPartyLabel="Delivery Partner"
                                status={dropoffRecord?.status}
                                expiresAt={dropoffRecord?.expires_at}
                                attemptCount={dropoffRecord?.attempt_count}
                                maxAttempts={dropoffRecord?.max_attempts}
                                verifiedAt={dropoffRecord?.verified_at}
                                generatedCode={generatedCodes[dropoffKey]}
                                loading={acting}
                                onRefreshStatus={() => void loadHandovers()}
                                onGenerate={() =>
                                  void handleGenerateHandover(dropoffType, job.id)
                                }
                              />
                            </div>
                          )}
                        <div className="mt-3 flex flex-wrap items-end gap-2">
                          <Input
                            label="Delivery Complaint (Optional)"
                            value={complaintInputs[job.id] ?? ""}
                            onChange={(e) =>
                              setComplaintInputs((prev) => ({
                                ...prev,
                                [job.id]: e.target.value,
                              }))
                            }
                            placeholder="Describe delay or issue"
                          />
                          <Button
                            variant="outline"
                            disabled={
                              acting ||
                              !(complaintInputs[job.id] ?? "").trim()
                            }
                            onClick={() =>
                              void client
                                .createDeliveryComplaint(
                                  job.id,
                                  "DELIVERY_ISSUE",
                                  complaintInputs[job.id] ?? "",
                                )
                                .then(() => {
                                  setComplaintInputs((prev) => ({
                                    ...prev,
                                    [job.id]: "",
                                  }));
                                  setNotice(
                                    `Complaint recorded for ${job.job_code}.`,
                                  );
                                })
                                .catch((e) =>
                                  setError(
                                    e instanceof Error
                                      ? e.message
                                      : "Failed to file complaint.",
                                  ),
                                )
                            }
                          >
                            Report Issue
                          </Button>
                        </div>
                      </div>
                    );
                  })}

                  {selected.pickup_mode === "SELF" &&
                    (selected.status === "CONFIRMED" ||
                      selected.status === "PICKUP_PENDING") && (
                      <HandoverVerificationCard
                        handoverTypeLabel="SELF Pickup (Owner → Renter)"
                        referenceLabel={selected.rental_code}
                        viewerRole={isRenter ? "RECEIVER" : "GIVER"}
                        recipientPartyLabel="Renter"
                        verifierPartyLabel="Owner"
                        status={latestHandoverFor("SELF_PICKUP")?.status}
                        expiresAt={latestHandoverFor("SELF_PICKUP")?.expires_at}
                        attemptCount={
                          latestHandoverFor("SELF_PICKUP")?.attempt_count
                        }
                        maxAttempts={
                          latestHandoverFor("SELF_PICKUP")?.max_attempts
                        }
                        verifiedAt={
                          latestHandoverFor("SELF_PICKUP")?.verified_at
                        }
                        generatedCode={
                          isRenter ? generatedCodes["SELF_PICKUP"] : undefined
                        }
                        loading={acting}
                        onRefreshStatus={() => void loadHandovers()}
                        onGenerate={
                          isRenter
                            ? () =>
                                void handleGenerateHandover(
                                  "SELF_PICKUP",
                                  undefined,
                                  activePassToken,
                                )
                            : undefined
                        }
                        onVerify={
                          isOwner
                            ? (code) =>
                                void handleVerifyHandover(
                                  "SELF_PICKUP",
                                  code,
                                  undefined,
                                  activePassToken,
                                )
                            : undefined
                        }
                      />
                    )}

                  {selected.return_mode === "SELF" &&
                    (selected.status === "ACTIVE" ||
                      selected.status === "RETURN_PENDING") && (
                      <HandoverVerificationCard
                        handoverTypeLabel="SELF Return (Renter → Owner)"
                        referenceLabel={selected.rental_code}
                        viewerRole={isOwner ? "RECEIVER" : "GIVER"}
                        recipientPartyLabel="Owner"
                        verifierPartyLabel="Renter"
                        status={latestHandoverFor("SELF_RETURN")?.status}
                        expiresAt={latestHandoverFor("SELF_RETURN")?.expires_at}
                        attemptCount={
                          latestHandoverFor("SELF_RETURN")?.attempt_count
                        }
                        maxAttempts={
                          latestHandoverFor("SELF_RETURN")?.max_attempts
                        }
                        verifiedAt={
                          latestHandoverFor("SELF_RETURN")?.verified_at
                        }
                        generatedCode={
                          isOwner ? generatedCodes["SELF_RETURN"] : undefined
                        }
                        loading={acting}
                        onRefreshStatus={() => void loadHandovers()}
                        onGenerate={
                          isOwner
                            ? () =>
                                void handleGenerateHandover(
                                  "SELF_RETURN",
                                  undefined,
                                  activePassToken,
                                )
                            : undefined
                        }
                        onVerify={
                          isRenter
                            ? (code) =>
                                void handleVerifyHandover(
                                  "SELF_RETURN",
                                  code,
                                  undefined,
                                  activePassToken,
                                )
                            : undefined
                        }
                      />
                    )}
                </div>
              </Card>

              <Card title="Lifecycle Audit History">
                <div className="space-y-2 text-xs text-[#34495E]">
                  {selected.events.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex items-center justify-between rounded bg-[#F2F4F5] px-3 py-2"
                    >
                      <span className="font-semibold text-[#172B40]">
                        {ev.event_type}
                        {ev.to_status ? ` → ${ev.to_status}` : ""}
                      </span>
                      <span>{new Date(ev.created_at).toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </Card>

              <EvidenceDisputesPanel
                rental={selected}
                onRentalUpdated={() => void loadRentals()}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
