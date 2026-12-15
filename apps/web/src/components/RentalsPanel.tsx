"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Input,
  useAuth,
} from "@anytime/design-system";
import type {
  DeliveryJob,
  RentalAgreement,
  RentalPassTokenResponse,
} from "@anytime/shared-types";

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

  const [pickupOtp, setPickupOtp] = useState("");
  const [returnOtp, setReturnOtp] = useState("");
  const [devOtpHint, setDevOtpHint] = useState<string | null>(null);
  const [deliveryJobs, setDeliveryJobs] = useState<DeliveryJob[]>([]);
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

  useEffect(() => {
    void loadDeliveryJobs();
  }, [loadDeliveryJobs]);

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

  async function handleInitiatePickup() {
    if (!selected || !activePassToken) return;
    setActing(true);
    setError(null);
    setDevOtpHint(null);
    try {
      const res = await client.initiatePickup(selected.id, activePassToken);
      setNotice(
        `Pickup OTP generated (expires ${new Date(
          res.expires_at,
        ).toLocaleTimeString()}). Share OTP with the renter at handover.`,
      );
      if (res.dev_otp) setDevOtpHint(`Dev Pickup OTP: ${res.dev_otp}`);
      await loadRentals();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to initiate pickup.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleVerifyPickup(event: FormEvent) {
    event.preventDefault();
    if (!selected || !activePassToken) return;
    setActing(true);
    setError(null);
    try {
      await client.verifyPickup(selected.id, pickupOtp, activePassToken);
      setPickupOtp("");
      setDevOtpHint(null);
      setNotice("Pickup OTP verified! Rental is now ACTIVE.");
      await loadRentals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Pickup verification failed.");
    } finally {
      setActing(false);
    }
  }

  async function handleInitiateReturn() {
    if (!selected || !activePassToken) return;
    setActing(true);
    setError(null);
    setDevOtpHint(null);
    try {
      const res = await client.initiateReturn(selected.id, activePassToken);
      setNotice(
        `Return OTP generated (expires ${new Date(
          res.expires_at,
        ).toLocaleTimeString()}). Provide OTP to the owner upon return.`,
      );
      if (res.dev_otp) setDevOtpHint(`Dev Return OTP: ${res.dev_otp}`);
      await loadRentals();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to initiate return.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleVerifyReturn(event: FormEvent) {
    event.preventDefault();
    if (!selected || !activePassToken) return;
    setActing(true);
    setError(null);
    try {
      await client.verifyReturn(selected.id, returnOtp, activePassToken);
      setReturnOtp("");
      setDevOtpHint(null);
      setNotice("Return OTP verified! Rental is now RETURNED.");
      await loadRentals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Return verification failed.");
    } finally {
      setActing(false);
    }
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
      {devOtpHint && <Alert tone="info">{devOtpHint}</Alert>}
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
                title="Fulfillment & OTP Lifecycle"
                subtitle="Independent pickup and return execution (SELF or optional DELIVERY)"
              >
                <div className="space-y-4">
                  {deliveryJobs.map((job) => {
                    const isSender =
                      (job.leg_type === "PICKUP" && isOwner) ||
                      (job.leg_type === "RETURN" && isRenter);
                    const isRecipient =
                      (job.leg_type === "PICKUP" && isRenter) ||
                      (job.leg_type === "RETURN" && isOwner);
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
                        <div className="mt-2 flex flex-wrap gap-2">
                          {isSender && job.status === "PARTNER_TO_PICKUP" && (
                            <Button
                              variant="accent"
                              disabled={acting}
                              onClick={() =>
                                void client
                                  .initiateDeliveryCollectionOtp(job.id)
                                  .then((res) => {
                                    setNotice(
                                      `Collection OTP issued for ${job.job_code}. Share with partner at pickup.`,
                                    );
                                    if (res.dev_otp)
                                      setDevOtpHint(
                                        `Dev Collection OTP: ${res.dev_otp}`,
                                      );
                                  })
                                  .catch((e) =>
                                    setError(
                                      e instanceof Error
                                        ? e.message
                                        : "Failed to issue collection OTP.",
                                    ),
                                  )
                              }
                            >
                              Issue Collection OTP for Courier
                            </Button>
                          )}
                          {isRecipient &&
                            (job.status === "ITEM_COLLECTED" ||
                              job.status === "IN_TRANSIT") && (
                              <Button
                                variant="accent"
                                disabled={acting}
                                onClick={() =>
                                  void client
                                    .initiateDeliveryCompletionOtp(job.id)
                                    .then((res) => {
                                      setNotice(
                                        `Delivery OTP issued for ${job.job_code}. Share with partner on arrival.`,
                                      );
                                      if (res.dev_otp)
                                        setDevOtpHint(
                                          `Dev Delivery OTP: ${res.dev_otp}`,
                                        );
                                    })
                                    .catch((e) =>
                                      setError(
                                        e instanceof Error
                                          ? e.message
                                          : "Failed to issue delivery OTP.",
                                      ),
                                    )
                                }
                              >
                                Issue Delivery OTP for Courier
                              </Button>
                            )}
                        </div>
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
                    isOwner &&
                    (selected.status === "CONFIRMED" ||
                      selected.status === "PICKUP_PENDING") && (
                      <Button
                        variant="accent"
                        disabled={acting || !activePassToken}
                        onClick={() => void handleInitiatePickup()}
                      >
                        Initiate Pickup & Generate OTP
                      </Button>
                    )}

                  {selected.pickup_mode === "SELF" &&
                    isRenter &&
                    selected.status === "PICKUP_PENDING" && (
                      <form
                        onSubmit={handleVerifyPickup}
                        className="flex flex-wrap items-end gap-3"
                      >
                        <Input
                          label="Enter Pickup OTP from Owner"
                          value={pickupOtp}
                          onChange={(e) => setPickupOtp(e.target.value)}
                          placeholder="6-digit OTP"
                          required
                        />
                        <Button
                          type="submit"
                          variant="primary"
                          disabled={acting || !activePassToken}
                        >
                          Verify Pickup & Activate
                        </Button>
                      </form>
                    )}

                  {selected.return_mode === "SELF" &&
                    isRenter &&
                    (selected.status === "ACTIVE" ||
                      selected.status === "RETURN_PENDING") && (
                      <Button
                        variant="accent"
                        disabled={acting || !activePassToken}
                        onClick={() => void handleInitiateReturn()}
                      >
                        Initiate Return & Generate OTP
                      </Button>
                    )}

                  {selected.return_mode === "SELF" &&
                    isOwner &&
                    selected.status === "RETURN_PENDING" && (
                      <form
                        onSubmit={handleVerifyReturn}
                        className="flex flex-wrap items-end gap-3"
                      >
                        <Input
                          label="Enter Return OTP from Renter"
                          value={returnOtp}
                          onChange={(e) => setReturnOtp(e.target.value)}
                          placeholder="6-digit OTP"
                          required
                        />
                        <Button
                          type="submit"
                          variant="primary"
                          disabled={acting || !activePassToken}
                        >
                          Verify Return
                        </Button>
                      </form>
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
            </div>
          )}
        </div>
      )}
    </div>
  );
}
