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
      setNotice("Counter-offer submitted.");
      setCounterNote("");
      setCounterMsg("");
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
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          <Button
            variant={direction === "incoming" ? "primary" : "outline"}
            onClick={() => setDirection("incoming")}
          >
            Incoming (Owner)
          </Button>
          <Button
            variant={direction === "outgoing" ? "primary" : "outline"}
            onClick={() => setDirection("outgoing")}
          >
            Outgoing (Renter)
          </Button>
          <Button
            variant={direction === "all" ? "primary" : "outline"}
            onClick={() => setDirection("all")}
          >
            All Requests
          </Button>
        </div>
        <Button variant="outline" onClick={() => void loadNegotiations()}>
          Refresh
        </Button>
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <Card title="Loading negotiations">
          <p className="text-sm text-[#5C6873]">Fetching rental requests...</p>
        </Card>
      ) : negotiations.length === 0 ? (
        <Card title="No Rental Negotiations Yet">
          <p className="text-sm text-[#5C6873]">
            Submit a rental request from Explore Rentals or wait for renters to
            request your listings.
          </p>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3">
            {negotiations.map((neg) => (
              <Card
                key={neg.id}
                title={neg.item_title}
                subtitle={`Owner: ${neg.owner_name} • Renter: ${neg.renter_name}`}
                className={
                  selected?.id === neg.id
                    ? "ring-2 ring-[#D99A36]"
                    : "cursor-pointer"
                }
              >
                <div className="flex items-center justify-between gap-2">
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
                  <Button
                    variant="outline"
                    onClick={() => setSelectedId(neg.id)}
                  >
                    Open Thread
                  </Button>
                </div>
              </Card>
            ))}
          </div>

          {selected && (
            <div className="space-y-4 lg:col-span-2">
              <Card
                title={selected.item_title}
                subtitle={`Status: ${selected.status} • Expires ${new Date(
                  selected.expires_at,
                ).toLocaleString()}`}
              >
                <div className="space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                    Immutable Offer & Counter-Offer History
                  </p>
                  {selected.offers.map((offer) => (
                    <div
                      key={offer.id}
                      className="rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 text-sm"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[#172B40]">
                          Offer #{offer.offer_number} (
                          {offer.offered_by_user_id === selected.owner_id
                            ? "Owner"
                            : "Renter"}
                          )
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
                      <p className="mt-1 text-[#252B32]">
                        Rate: ₹{(offer.daily_rate_paise / 100).toFixed(0)}/day •
                        Total: ₹{(offer.total_rental_paise / 100).toFixed(0)} •
                        Deposit: ₹
                        {(offer.security_deposit_paise / 100).toFixed(0)}
                      </p>
                      <p className="text-xs text-[#5C6873]">
                        Window: {new Date(offer.start_at).toLocaleString()} →{" "}
                        {new Date(offer.end_at).toLocaleString()}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <Badge tone="neutral">
                          Pickup: {offer.pickup_mode}
                          {offer.pickup_mode === "DELIVERY"
                            ? ` (₹${(
                                offer.pickup_delivery_fee_paise / 100
                              ).toFixed(0)})`
                            : ""}
                        </Badge>
                        <Badge tone="neutral">
                          Return: {offer.return_mode}
                          {offer.return_mode === "DELIVERY"
                            ? ` (₹${(
                                offer.return_delivery_fee_paise / 100
                              ).toFixed(0)})`
                            : ""}
                        </Badge>
                      </div>
                      {offer.terms_note && (
                        <p className="mt-1 text-xs text-[#34495E]">
                          Notes: {offer.terms_note}
                        </p>
                      )}
                    </div>
                  ))}
                </div>

                {isOpen && (
                  <div className="mt-4 flex flex-wrap gap-2 border-t border-[#F2F4F5] pt-4">
                    {canRespond ? (
                      <>
                        <Button
                          variant="accent"
                          disabled={acting}
                          onClick={() => void handleAccept()}
                        >
                          Accept & Confirm Rental
                        </Button>
                        <Button
                          variant="outline"
                          disabled={acting}
                          onClick={() => void handleReject()}
                        >
                          Reject
                        </Button>
                      </>
                    ) : (
                      <Badge tone="neutral">
                        Waiting for counterparty response
                      </Badge>
                    )}
                    <Button
                      variant="outline"
                      disabled={acting}
                      onClick={() => void handleCancel()}
                    >
                      Cancel Request
                    </Button>
                  </div>
                )}
              </Card>

              {canRespond && (
                <Card
                  title="Send Counter-Offer"
                  subtitle="Creates a new offer record and supersedes the current pending offer"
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
                    <div className="space-y-1">
                      <label className="block text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                        Pickup Mode
                      </label>
                      <select
                        value={counterPickupMode}
                        onChange={(e) =>
                          setCounterPickupMode(
                            e.target.value as FulfillmentMode,
                          )
                        }
                        className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                      >
                        <option value="SELF">SELF (Always available)</option>
                        <option value="DELIVERY">DELIVERY (If offered)</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <label className="block text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                        Return Mode
                      </label>
                      <select
                        value={counterReturnMode}
                        onChange={(e) =>
                          setCounterReturnMode(
                            e.target.value as FulfillmentMode,
                          )
                        }
                        className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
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
                    <div className="md:col-span-2">
                      <Button type="submit" variant="primary" disabled={acting}>
                        Send Counter-Offer
                      </Button>
                    </div>
                  </form>
                </Card>
              )}

              <Card title="Negotiation Messages">
                <div className="space-y-2">
                  {selected.messages.length === 0 ? (
                    <p className="text-sm text-[#5C6873]">No messages yet.</p>
                  ) : (
                    selected.messages.map((msg) => (
                      <div
                        key={msg.id}
                        className="rounded border border-[#DCE1E5] px-3 py-2 text-sm"
                      >
                        <span className="font-semibold text-[#172B40]">
                          {msg.sender_id === selected.owner_id
                            ? selected.owner_name
                            : selected.renter_name}
                          :
                        </span>{" "}
                        <span className="text-[#252B32]">
                          {msg.message_text}
                        </span>
                      </div>
                    ))
                  )}
                </div>
                {isOpen && (
                  <form
                    onSubmit={handleSendMessage}
                    className="mt-3 flex gap-2"
                  >
                    <input
                      value={messageText}
                      onChange={(e) => setMessageText(e.target.value)}
                      placeholder="Write a message..."
                      className="flex-1 rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                    />
                    <Button type="submit" variant="outline" disabled={acting}>
                      Send
                    </Button>
                  </form>
                )}
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
