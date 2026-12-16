"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  CalendarIcon,
  Card,
  CardSkeletonGrid,
  CheckCircleIcon,
  ClockIcon,
  EmptyState,
  Input,
  MessageSquareIcon,
  RefreshIcon,
  TruckIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  FulfillmentMode,
  NegotiationSummary,
} from "@anytime/shared-types";

export interface NegotiationsPanelProps {
  onRentalConfirmed?: (rentalId: string) => void;
}

export function NegotiationsPanel({
  onRentalConfirmed,
}: NegotiationsPanelProps) {
  const { user, client } = useAuth();
  const [direction, setDirection] = useState<"all" | "incoming" | "outgoing">(
    user?.active_role === "OWNER" ? "incoming" : "outgoing",
  );
  const [negotiations, setNegotiations] = useState<NegotiationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [messageText, setMessageText] = useState("");
  const [counterDailyRupees, setCounterDailyRupees] = useState("");
  const [counterDepositRupees, setCounterDepositRupees] = useState("");
  const [counterPickupMode, setCounterPickupMode] =
    useState<FulfillmentMode>("SELF");
  const [counterReturnMode, setCounterReturnMode] =
    useState<FulfillmentMode>("SELF");
  const [counterNote, setCounterNote] = useState("");
  const [counterMsg, setCounterMsg] = useState("");
  const [showCounterForm, setShowCounterForm] = useState(false);
  const [acting, setActing] = useState(false);

  const loadNegotiations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await client.listNegotiations(direction);
      setNegotiations(list);
      setSelectedId((prev) =>
        prev && list.some((n) => n.id === prev) ? prev : (list[0]?.id ?? null),
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load negotiations.",
      );
    } finally {
      setLoading(false);
    }
  }, [client, direction]);

  useEffect(() => {
    void loadNegotiations();
  }, [loadNegotiations]);

  useEffect(() => {
    if (!user) return;
    setDirection(user.active_role === "OWNER" ? "incoming" : "outgoing");
  }, [user?.active_role, user]);

  const selected =
    negotiations.find((n) => n.id === selectedId) ?? negotiations[0] ?? null;
  const currentOffer =
    selected?.offers.find((o) => o.id === selected.current_offer_id) ??
    selected?.offers[selected.offers.length - 1] ??
    null;

  useEffect(() => {
    if (!currentOffer) return;
    setCounterDailyRupees(String(Math.round(currentOffer.daily_rate_paise / 100)));
    setCounterDepositRupees(
      String(Math.round(currentOffer.security_deposit_paise / 100)),
    );
    setCounterPickupMode(currentOffer.pickup_mode);
    setCounterReturnMode(currentOffer.return_mode);
    setShowCounterForm(false);
  }, [currentOffer]);

  if (!user) return null;

  const isOpen =
    selected?.status === "REQUESTED" || selected?.status === "NEGOTIATING";
  const canRespond =
    Boolean(selected && currentOffer && isOpen) &&
    currentOffer?.offered_by_user_id !== user.id;

  async function handleSendMessage(event: FormEvent) {
    event.preventDefault();
    if (!selected || !messageText.trim()) return;
    setActing(true);
    setError(null);
    try {
      await client.sendNegotiationMessage(selected.id, messageText.trim());
      setMessageText("");
      await loadNegotiations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setActing(false);
    }
  }

  async function handleCounterOffer(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      await client.counterOffer(selected.id, {
        daily_rate_paise: Math.round(Number(counterDailyRupees) * 100),
        security_deposit_paise: Math.round(Number(counterDepositRupees) * 100),
        pickup_mode: counterPickupMode,
        return_mode: counterReturnMode,
        terms_note: counterNote || undefined,
        message_text: counterMsg || undefined,
      });
      setNotice("Counter-offer submitted to thread.");
      setCounterNote("");
      setCounterMsg("");
      setShowCounterForm(false);
      await loadNegotiations();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to submit counter-offer.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleAccept() {
    if (!selected) return;
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      const confirmed = await client.acceptNegotiation(selected.id);
      setNotice(
        `Rental confirmed! Rental ID: ${confirmed.rental.rental_code}. Rental Pass issued.`,
      );
      await loadNegotiations();
      onRentalConfirmed?.(confirmed.rental.id);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to confirm rental.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleReject() {
    if (!selected) return;
    setActing(true);
    setError(null);
    try {
      await client.rejectNegotiation(selected.id, "Declined in workspace");
      setNotice("Negotiation rejected.");
      await loadNegotiations();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to reject negotiation.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleCancel() {
    if (!selected) return;
    setActing(true);
    setError(null);
    try {
      await client.cancelNegotiation(selected.id);
      setNotice("Negotiation cancelled.");
      await loadNegotiations();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to cancel negotiation.",
      );
    } finally {
      setActing(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#242424]">
            Rental Requests & Negotiations
          </h1>
          <p className="mt-1 text-sm text-[#737373]">
            Agree on rental rates, deposits, and independent pickup/return
            modes before confirming an immutable Rental ID.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap rounded-xl border border-[#EAEAEA] bg-white p-1 shadow-xs">
            {(
              [
                { key: "incoming", label: "Incoming (Owner)" },
                { key: "outgoing", label: "Outgoing (Renter)" },
                { key: "all", label: "All" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.key}
                type="button"
                onClick={() => setDirection(opt.key)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  direction === opt.key
                    ? "bg-[#F5C542] text-[#242424]"
                    : "text-[#242424] hover:bg-[#FFF9E8]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadNegotiations()}
          >
            <RefreshIcon size={14} /> Refresh
          </Button>
        </div>
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <CardSkeletonGrid
          count={3}
          columnsClass="grid gap-4 md:grid-cols-3"
        />
      ) : negotiations.length === 0 ? (
        <EmptyState
          icon={<MessageSquareIcon size={22} />}
          title="No Rental Negotiations Yet"
          description="Submit a rental request from Explore Rentals, or switch to Incoming to review requests on your owner listings."
        />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-12">
          <div className="min-w-0 space-y-2.5 lg:col-span-4">
            {negotiations.map((neg) => {
              const latest =
                neg.offers.find((o) => o.id === neg.current_offer_id) ??
                neg.offers[neg.offers.length - 1];
              const isSelected = selected?.id === neg.id;
              return (
                <button
                  key={neg.id}
                  type="button"
                  onClick={() => setSelectedId(neg.id)}
                  className={`w-full rounded-xl border p-4 text-left transition ${
                    isSelected
                      ? "border-[#242424] bg-white shadow-card-hover ring-2 ring-[#D99B00]/50"
                      : "border-[#EAEAEA] bg-white shadow-card hover:border-[#E9AD16]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-bold text-[#242424]">
                      {neg.item_title}
                    </p>
                    <Badge
                      tone={
                        neg.status === "ACCEPTED"
                          ? "success"
                          : neg.status === "REJECTED" ||
                              neg.status === "CANCELLED" ||
                              neg.status === "EXPIRED"
                            ? "neutral"
                            : "accent"
                      }
                    >
                      {neg.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-[#737373]">
                    {neg.owner_name} ↔ {neg.renter_name}
                  </p>
                  {latest && (
                    <div className="mt-2.5 flex items-center justify-between border-t border-[#FFF9E8] pt-2 text-xs">
                      <span className="font-semibold text-[#242424]">
                        ₹{(latest.daily_rate_paise / 100).toFixed(0)}/day
                      </span>
                      <span className="text-[#737373]">
                        {latest.pickup_mode} → {latest.return_mode}
                      </span>
                    </div>
                  )}
                </button>
              );
            })}
          </div>

          {selected && (
            <div className="min-w-0 space-y-4 lg:col-span-8">
              <Card
                title={selected.item_title}
                subtitle={`Owner: ${selected.owner_name} • Renter: ${selected.renter_name}`}
                headerExtra={
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1 text-xs text-[#737373]">
                      <ClockIcon size={13} /> Expires{" "}
                      {new Date(selected.expires_at).toLocaleDateString()}
                    </span>
                    <Badge
                      tone={
                        selected.status === "ACCEPTED"
                          ? "success"
                          : selected.status === "REQUESTED" ||
                              selected.status === "NEGOTIATING"
                            ? "accent"
                            : "neutral"
                      }
                    >
                      {selected.status}
                    </Badge>
                  </div>
                }
              >
                {currentOffer && (
                  <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wider text-[#242424]">
                        Current Terms on Table (Offer #{currentOffer.offer_number})
                      </span>
                      <Badge
                        tone={
                          currentOffer.status === "ACCEPTED"
                            ? "success"
                            : currentOffer.status === "PENDING"
                              ? "accent"
                              : "neutral"
                        }
                      >
                        {currentOffer.status}
                      </Badge>
                    </div>
                    <div className="mt-3 grid gap-3 sm:grid-cols-3">
                      <div className="rounded-lg border border-[#EAEAEA] bg-white p-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          Daily / Total Rate
                        </p>
                        <p className="mt-0.5 text-base font-bold text-[#242424]">
                          ₹{(currentOffer.daily_rate_paise / 100).toFixed(0)}/day
                        </p>
                        <p className="text-xs text-[#737373]">
                          Rental Total ₹
                          {(currentOffer.total_rental_paise / 100).toFixed(0)}
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#EAEAEA] bg-white p-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          Security Deposit
                        </p>
                        <p className="mt-0.5 text-base font-bold text-[#242424]">
                          ₹{(currentOffer.security_deposit_paise / 100).toFixed(0)}
                        </p>
                        <p className="text-xs text-[#737373]">
                          Refundable security hold
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#EAEAEA] bg-white p-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                          Fulfillment Legs
                        </p>
                        <p className="mt-0.5 flex items-center gap-1 text-xs font-semibold text-[#242424]">
                          <TruckIcon size={13} /> Pickup:{" "}
                          {currentOffer.pickup_mode}
                          {currentOffer.pickup_mode === "DELIVERY"
                            ? ` (₹${(currentOffer.pickup_delivery_fee_paise / 100).toFixed(0)})`
                            : ""}
                        </p>
                        <p className="mt-0.5 text-xs font-semibold text-[#242424]">
                          Return: {currentOffer.return_mode}
                          {currentOffer.return_mode === "DELIVERY"
                            ? ` (₹${(currentOffer.return_delivery_fee_paise / 100).toFixed(0)})`
                            : ""}
                        </p>
                      </div>
                    </div>
                    <p className="mt-2.5 flex items-center gap-1.5 text-xs text-[#737373]">
                      <CalendarIcon size={13} />
                      {new Date(currentOffer.start_at).toLocaleString()} →{" "}
                      {new Date(currentOffer.end_at).toLocaleString()}
                    </p>
                    {currentOffer.terms_note && (
                      <p className="mt-2 rounded-lg border border-[#EAEAEA] bg-white px-3 py-2 text-xs text-[#242424]">
                        Terms note: {currentOffer.terms_note}
                      </p>
                    )}
                  </div>
                )}

                {isOpen && (
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#FFF9E8] pt-4">
                    <div className="flex flex-wrap items-center gap-2">
                      {canRespond ? (
                        <>
                          <Button
                            variant="accent"
                            disabled={acting}
                            onClick={() => void handleAccept()}
                          >
                            <CheckCircleIcon size={15} /> Accept & Confirm Rental
                          </Button>
                          <Button
                            variant="outline"
                            disabled={acting}
                            onClick={() =>
                              setShowCounterForm((prev) => !prev)
                            }
                          >
                            {showCounterForm
                              ? "Hide Counter-Offer"
                              : "Propose Counter-Offer"}
                          </Button>
                          <Button
                            variant="outline"
                            disabled={acting}
                            onClick={() => void handleReject()}
                          >
                            Decline
                          </Button>
                        </>
                      ) : (
                        <Badge tone="neutral">
                          Waiting for counterparty response
                        </Badge>
                      )}
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={acting}
                      onClick={() => void handleCancel()}
                    >
                      Cancel Request
                    </Button>
                  </div>
                )}
              </Card>

              {canRespond && showCounterForm && (
                <Card
                  title="Send Counter-Offer"
                  subtitle="Creates a new immutable offer record and supersedes the current pending offer"
                >
                  <form
                    onSubmit={handleCounterOffer}
                    className="grid gap-3 md:grid-cols-2"
                  >
                    <Input
                      label="Daily Rate (₹)"
                      type="number"
                      min="1"
                      value={counterDailyRupees}
                      onChange={(e) => setCounterDailyRupees(e.target.value)}
                      required
                    />
                    <Input
                      label="Security Deposit (₹)"
                      type="number"
                      min="0"
                      value={counterDepositRupees}
                      onChange={(e) => setCounterDepositRupees(e.target.value)}
                      required
                    />
                    <div className="space-y-1.5">
                      <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#242424]">
                        Pickup Mode
                      </label>
                      <select
                        value={counterPickupMode}
                        onChange={(e) =>
                          setCounterPickupMode(
                            e.target.value as FulfillmentMode,
                          )
                        }
                        className="w-full rounded-lg border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                      >
                        <option value="SELF">SELF (Always available)</option>
                        <option value="DELIVERY">DELIVERY (If offered)</option>
                      </select>
                    </div>
                    <div className="space-y-1.5">
                      <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#242424]">
                        Return Mode
                      </label>
                      <select
                        value={counterReturnMode}
                        onChange={(e) =>
                          setCounterReturnMode(
                            e.target.value as FulfillmentMode,
                          )
                        }
                        className="w-full rounded-lg border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                      >
                        <option value="SELF">SELF (Always available)</option>
                        <option value="DELIVERY">DELIVERY (If offered)</option>
                      </select>
                    </div>
                    <Input
                      label="Terms Note (Optional)"
                      value={counterNote}
                      onChange={(e) => setCounterNote(e.target.value)}
                    />
                    <Input
                      label="Message (Optional)"
                      value={counterMsg}
                      onChange={(e) => setCounterMsg(e.target.value)}
                    />
                    <div className="flex justify-end gap-2 md:col-span-2">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => setShowCounterForm(false)}
                      >
                        Cancel
                      </Button>
                      <Button type="submit" variant="primary" disabled={acting}>
                        Send Counter-Offer
                      </Button>
                    </div>
                  </form>
                </Card>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <Card
                  title="Offer Ledger"
                  subtitle="Every historical offer preserved immutably"
                >
                  <div className="space-y-2">
                    {selected.offers.map((offer) => (
                      <div
                        key={offer.id}
                        className="rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#242424]">
                            Offer #{offer.offer_number} •{" "}
                            {offer.offered_by_user_id === selected.owner_id
                              ? "Owner"
                              : "Renter"}
                          </span>
                          <Badge
                            tone={
                              offer.status === "ACCEPTED"
                                ? "success"
                                : offer.status === "PENDING"
                                  ? "accent"
                                  : "neutral"
                            }
                          >
                            {offer.status}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[#242424]">
                          ₹{(offer.daily_rate_paise / 100).toFixed(0)}/day •
                          Total ₹{(offer.total_rental_paise / 100).toFixed(0)} •
                          Deposit ₹
                          {(offer.security_deposit_paise / 100).toFixed(0)}
                        </p>
                      </div>
                    ))}
                  </div>
                </Card>

                <Card
                  title="Negotiation Thread"
                  subtitle="Direct messages linked to this rental request"
                >
                  <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                    {selected.messages.length === 0 ? (
                      <p className="text-xs text-[#737373]">No messages yet.</p>
                    ) : (
                      selected.messages.map((msg) => {
                        const isMine = msg.sender_id === user.id;
                        return (
                          <div
                            key={msg.id}
                            className={`rounded-xl px-3 py-2 text-xs ${
                              isMine
                                ? "ml-6 bg-[#F5C542] text-[#242424]"
                                : "mr-6 border border-[#EAEAEA] bg-[#FFF9E8] text-[#242424]"
                            }`}
                          >
                            <p
                              className={`text-[10px] font-semibold uppercase tracking-wide ${
                                isMine ? "text-white/75" : "text-[#737373]"
                              }`}
                            >
                              {msg.sender_id === selected.owner_id
                                ? selected.owner_name
                                : selected.renter_name}
                            </p>
                            <p className="mt-0.5 leading-relaxed">
                              {msg.message_text}
                            </p>
                          </div>
                        );
                      })
                    )}
                  </div>
                  {isOpen && (
                    <form
                      onSubmit={handleSendMessage}
                      className="mt-3 flex gap-2 border-t border-[#FFF9E8] pt-3"
                    >
                      <input
                        value={messageText}
                        onChange={(e) => setMessageText(e.target.value)}
                        placeholder="Write a message..."
                        className="flex-1 rounded-lg border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424] focus:border-[#242424] focus:outline-none"
                      />
                      <Button type="submit" variant="primary" disabled={acting}>
                        Send
                      </Button>
                    </form>
                  )}
                </Card>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
