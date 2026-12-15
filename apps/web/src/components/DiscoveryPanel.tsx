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
  DeliveryQuote,
  FulfillmentMode,
  ItemSummary,
} from "@anytime/shared-types";

export interface DiscoveryPanelProps {
  onRequestCreated?: () => void;
}

export function DiscoveryPanel({ onRequestCreated }: DiscoveryPanelProps) {
  const { user, client } = useAuth();
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<ItemSummary | null>(null);

  const [queryText, setQueryText] = useState("");
  const [city, setCity] = useState("");
  const [category, setCategory] = useState("");
  const [maxDailyRupees, setMaxDailyRupees] = useState("");
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [radiusKm, setRadiusKm] = useState("15");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");

  const [reqStartAt, setReqStartAt] = useState("");
  const [reqEndAt, setReqEndAt] = useState("");
  const [reqDailyRupees, setReqDailyRupees] = useState("");
  const [reqDepositRupees, setReqDepositRupees] = useState("");
  const [reqPickupMode, setReqPickupMode] = useState<FulfillmentMode>("SELF");
  const [reqReturnMode, setReqReturnMode] = useState<FulfillmentMode>("SELF");
  const [reqDeliveryAddress, setReqDeliveryAddress] = useState("");
  const [reqDeliveryLat, setReqDeliveryLat] = useState("");
  const [reqDeliveryLng, setReqDeliveryLng] = useState("");
  const [deliveryQuote, setDeliveryQuote] = useState<DeliveryQuote | null>(null);
  const [reqMessage, setReqMessage] = useState("");
  const [reqSubmitting, setReqSubmitting] = useState(false);
  const [reqNotice, setReqNotice] = useState<string | null>(null);
  const [reqError, setReqError] = useState<string | null>(null);

  const runSearch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const parsedMaxRate = maxDailyRupees.trim()
        ? Math.round(Number(maxDailyRupees) * 100)
        : undefined;
      const hasCoords = lat.trim() !== "" && lng.trim() !== "";
      const res = await client.discoverItems({
        q: queryText || undefined,
        city: city || undefined,
        category: category || undefined,
        max_daily_rate_paise:
          parsedMaxRate && !Number.isNaN(parsedMaxRate)
            ? parsedMaxRate
            : undefined,
        lat: hasCoords ? Number(lat) : undefined,
        lng: hasCoords ? Number(lng) : undefined,
        radius_km: hasCoords && radiusKm ? Number(radiusKm) : undefined,
        start_at: startAt ? new Date(startAt).toISOString() : undefined,
        end_at: endAt ? new Date(endAt).toISOString() : undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to search rental items.",
      );
    } finally {
      setLoading(false);
    }
  }, [
    category,
    city,
    client,
    endAt,
    lat,
    lng,
    maxDailyRupees,
    queryText,
    radiusKm,
    startAt,
  ]);

  useEffect(() => {
    void runSearch();
  }, [runSearch]);

  useEffect(() => {
    if (!selectedItem) return;
    setReqDailyRupees(String(Math.round(selectedItem.daily_rate_paise / 100)));
    setReqDepositRupees(
      String(Math.round(selectedItem.security_deposit_paise / 100)),
    );
    setReqPickupMode("SELF");
    setReqReturnMode("SELF");
    setReqDeliveryAddress("");
    setReqDeliveryLat("");
    setReqDeliveryLng("");
    setDeliveryQuote(null);
    setReqNotice(null);
    setReqError(null);
  }, [selectedItem]);

  useEffect(() => {
    if (!selectedItem) return;
    if (reqPickupMode === "SELF" && reqReturnMode === "SELF") {
      setDeliveryQuote(null);
      return;
    }
    const hasCoords =
      reqDeliveryLat.trim() !== "" && reqDeliveryLng.trim() !== "";
    void client
      .getDeliveryQuote({
        itemId: selectedItem.id,
        pickupMode: reqPickupMode,
        returnMode: reqReturnMode,
        deliveryLat: hasCoords ? Number(reqDeliveryLat) : undefined,
        deliveryLng: hasCoords ? Number(reqDeliveryLng) : undefined,
      })
      .then(setDeliveryQuote)
      .catch(() => setDeliveryQuote(null));
  }, [
    client,
    reqDeliveryLat,
    reqDeliveryLng,
    reqPickupMode,
    reqReturnMode,
    selectedItem,
  ]);

  async function handleCreateRequest(event: FormEvent) {
    event.preventDefault();
    if (!selectedItem) return;
    setReqSubmitting(true);
    setReqNotice(null);
    setReqError(null);
    try {
      const hasCoords =
        reqDeliveryLat.trim() !== "" && reqDeliveryLng.trim() !== "";
      await client.createRentalRequest({
        item_id: selectedItem.id,
        start_at: new Date(reqStartAt).toISOString(),
        end_at: new Date(reqEndAt).toISOString(),
        proposed_daily_rate_paise: Math.round(Number(reqDailyRupees) * 100),
        proposed_deposit_paise: Math.round(Number(reqDepositRupees || "0") * 100),
        pickup_mode: reqPickupMode,
        return_mode: reqReturnMode,
        delivery_address: reqDeliveryAddress || undefined,
        delivery_latitude: hasCoords ? Number(reqDeliveryLat) : undefined,
        delivery_longitude: hasCoords ? Number(reqDeliveryLng) : undefined,
        initial_message: reqMessage || undefined,
      });
      setReqNotice("Rental request sent! Switching to Negotiations...");
      setReqMessage("");
      onRequestCreated?.();
    } catch (err) {
      setReqError(
        err instanceof Error ? err.message : "Failed to send rental request.",
      );
    } finally {
      setReqSubmitting(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void runSearch();
  }

  return (
    <div className="space-y-6">
      <Card
        title="Nearby Rental Discovery"
        subtitle="Rental-only catalog — self-pickup and self-return are always available"
      >
        <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4">
          <Input
            label="Keyword"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            placeholder="Camera, drill, tent..."
          />
          <Input
            label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="e.g. Bengaluru"
          />
          <Input
            label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            placeholder="e.g. Cameras, Tools"
          />
          <Input
            label="Max Daily Rate (₹)"
            type="number"
            min="1"
            value={maxDailyRupees}
            onChange={(e) => setMaxDailyRupees(e.target.value)}
            placeholder="e.g. 1500"
          />
          <Input
            label="Latitude (Optional)"
            type="number"
            step="any"
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            placeholder="12.9716"
          />
          <Input
            label="Longitude (Optional)"
            type="number"
            step="any"
            value={lng}
            onChange={(e) => setLng(e.target.value)}
            placeholder="77.5946"
          />
          <Input
            label="Radius (km)"
            type="number"
            min="1"
            max="500"
            value={radiusKm}
            onChange={(e) => setRadiusKm(e.target.value)}
          />
          <div className="flex items-end gap-2">
            <Button type="submit" variant="primary" className="w-full">
              Search
            </Button>
          </div>
          <Input
            label="Available From"
            type="datetime-local"
            value={startAt}
            onChange={(e) => setStartAt(e.target.value)}
          />
          <Input
            label="Available Until"
            type="datetime-local"
            value={endAt}
            onChange={(e) => setEndAt(e.target.value)}
          />
          <div className="flex items-end gap-2 md:col-span-2">
            <Button
              variant="outline"
              onClick={() => {
                setLat("12.9716");
                setLng("77.5946");
                setRadiusKm("15");
              }}
            >
              Use Bengaluru Center
            </Button>
            <Button
              variant="outline"
              onClick={() => {
                setQueryText("");
                setCity("");
                setCategory("");
                setMaxDailyRupees("");
                setLat("");
                setLng("");
                setStartAt("");
                setEndAt("");
              }}
            >
              Reset Filters
            </Button>
          </div>
        </form>
      </Card>

      {error && <Alert tone="error">{error}</Alert>}

      {selectedItem && (
        <Card
          title={selectedItem.title}
          subtitle={`${selectedItem.category} • ${selectedItem.city}${
            selectedItem.neighborhood ? `, ${selectedItem.neighborhood}` : ""
          }`}
        >
          <p className="text-sm leading-relaxed text-[#252B32]">
            {selectedItem.description}
          </p>
          <div className="mt-3 grid gap-2 text-sm text-[#34495E] sm:grid-cols-2">
            <p>Condition: {selectedItem.condition_summary}</p>
            <p>Owner: {selectedItem.owner.full_name}</p>
            <p>
              Daily Rate: ₹{(selectedItem.daily_rate_paise / 100).toFixed(0)} /
              day
            </p>
            <p>
              Security Deposit: ₹
              {(selectedItem.security_deposit_paise / 100).toFixed(0)}
            </p>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Badge tone="success">Self-Pickup Available</Badge>
            <Badge tone="success">Self-Return Available</Badge>
            {selectedItem.allows_delivery_pickup && (
              <Badge tone="accent">Optional Delivery Pickup</Badge>
            )}
            {selectedItem.allows_delivery_return && (
              <Badge tone="accent">Optional Delivery Return</Badge>
            )}
          </div>
          <div className="mt-4 flex items-center justify-between">
            <p className="text-xs text-[#5C6873]">
              Self-pickup and self-return are always available.
            </p>
            <Button variant="outline" onClick={() => setSelectedItem(null)}>
              Close Detail
            </Button>
          </div>

          {user && selectedItem.owner_id !== user.id ? (
            <form
              onSubmit={handleCreateRequest}
              className="mt-5 space-y-3 border-t border-[#DCE1E5] pt-4"
            >
              <p className="text-sm font-semibold text-[#172B40]">
                Request Rental & Negotiate Terms
              </p>
              {reqNotice && <Alert tone="success">{reqNotice}</Alert>}
              {reqError && <Alert tone="error">{reqError}</Alert>}
              <div className="grid gap-3 md:grid-cols-2">
                <Input
                  label="Rental Start"
                  type="datetime-local"
                  value={reqStartAt}
                  onChange={(e) => setReqStartAt(e.target.value)}
                  required
                />
                <Input
                  label="Rental End"
                  type="datetime-local"
                  value={reqEndAt}
                  onChange={(e) => setReqEndAt(e.target.value)}
                  required
                />
                <Input
                  label="Proposed Daily Rate (₹)"
                  type="number"
                  min="1"
                  value={reqDailyRupees}
                  onChange={(e) => setReqDailyRupees(e.target.value)}
                  required
                />
                <Input
                  label="Proposed Deposit (₹)"
                  type="number"
                  min="0"
                  value={reqDepositRupees}
                  onChange={(e) => setReqDepositRupees(e.target.value)}
                  required
                />
                <div className="space-y-1">
                  <label className="block text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                    Pickup Mode
                  </label>
                  <select
                    value={reqPickupMode}
                    onChange={(e) =>
                      setReqPickupMode(e.target.value as FulfillmentMode)
                    }
                    className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                  >
                    <option value="SELF">SELF (Always available)</option>
                    {selectedItem.allows_delivery_pickup && (
                      <option value="DELIVERY">DELIVERY (Optional)</option>
                    )}
                  </select>
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                    Return Mode
                  </label>
                  <select
                    value={reqReturnMode}
                    onChange={(e) =>
                      setReqReturnMode(e.target.value as FulfillmentMode)
                    }
                    className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                  >
                    <option value="SELF">SELF (Always available)</option>
                    {selectedItem.allows_delivery_return && (
                      <option value="DELIVERY">DELIVERY (Optional)</option>
                    )}
                  </select>
                </div>
                {(reqPickupMode === "DELIVERY" ||
                  reqReturnMode === "DELIVERY") && (
                  <>
                    <div className="md:col-span-2">
                      <Input
                        label="Delivery Address"
                        value={reqDeliveryAddress}
                        onChange={(e) => setReqDeliveryAddress(e.target.value)}
                        placeholder="Street, neighborhood, landmark"
                        required
                      />
                    </div>
                    <Input
                      label="Delivery Latitude (Optional)"
                      type="number"
                      step="any"
                      value={reqDeliveryLat}
                      onChange={(e) => setReqDeliveryLat(e.target.value)}
                    />
                    <Input
                      label="Delivery Longitude (Optional)"
                      type="number"
                      step="any"
                      value={reqDeliveryLng}
                      onChange={(e) => setReqDeliveryLng(e.target.value)}
                    />
                    {deliveryQuote && (
                      <div className="rounded border border-[#DCE1E5] bg-[#F2F4F5] p-3 text-xs text-[#172B40] md:col-span-2">
                        <p className="font-semibold">
                          Estimated Delivery Charges ({deliveryQuote.pricing_rule_code}):
                        </p>
                        <p className="mt-1">
                          Pickup Delivery: ₹
                          {(deliveryQuote.pickup_delivery_fee_paise / 100).toFixed(0)} •
                          Return Delivery: ₹
                          {(deliveryQuote.return_delivery_fee_paise / 100).toFixed(0)} •
                          Total Delivery: ₹
                          {(deliveryQuote.total_delivery_fee_paise / 100).toFixed(0)}
                        </p>
                      </div>
                    )}
                  </>
                )}
                <div className="md:col-span-2">
                  <Input
                    label="Message to Owner (Optional)"
                    value={reqMessage}
                    onChange={(e) => setReqMessage(e.target.value)}
                    placeholder="Pickup timing or usage notes..."
                  />
                </div>
              </div>
              <Button type="submit" variant="accent" disabled={reqSubmitting}>
                {reqSubmitting ? "Sending..." : "Send Rental Request"}
              </Button>
            </form>
          ) : (
            <p className="mt-4 text-xs text-[#5C6873]">
              You own this listing and cannot negotiate on your own item.
            </p>
          )}
        </Card>
      )}

      {loading ? (
        <Card title="Searching catalog">
          <p className="text-sm text-[#5C6873]">
            Loading available rental listings...
          </p>
        </Card>
      ) : items.length === 0 ? (
        <Card title="No Matching Rental Items">
          <p className="text-sm text-[#5C6873]">
            No active listings matched your filters. Switch to Owner mode to
            publish an item or widen your search radius.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#5C6873]">
            Showing {items.length} of {total} active rental items
          </p>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <Card
                key={item.id}
                title={item.title}
                subtitle={`${item.category} • ${item.city}${
                  item.distance_km !== null && item.distance_km !== undefined
                    ? ` • ${item.distance_km} km away`
                    : ""
                }`}
              >
                <p className="text-lg font-bold text-[#172B40]">
                  ₹{(item.daily_rate_paise / 100).toFixed(0)}
                  <span className="text-xs font-normal text-[#5C6873]">
                    {" "}
                    / day
                  </span>
                </p>
                <p className="mt-1 text-xs text-[#5C6873]">
                  Deposit: ₹{(item.security_deposit_paise / 100).toFixed(0)}
                </p>
                <p className="mt-2 line-clamp-2 text-sm text-[#34495E]">
                  {item.description}
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <Badge tone="success">Self-Pickup</Badge>
                  <Badge tone="success">Self-Return</Badge>
                  {(item.allows_delivery_pickup ||
                    item.allows_delivery_return) && (
                    <Badge tone="accent">Delivery Optional</Badge>
                  )}
                </div>
                <div className="mt-4">
                  <Button
                    variant="outline"
                    onClick={() => setSelectedItem(item)}
                  >
                    Inspect Listing
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
