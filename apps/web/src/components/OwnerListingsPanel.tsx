"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  AnytimeMap,
  Badge,
  Button,
  Card,
  Input,
  LocationSearchInput,
  useAuth,
} from "@anytime/design-system";
import type {
  ItemSummary,
  MapRuntimeConfig,
  MyMembershipsResponse,
} from "@anytime/shared-types";

export function OwnerListingsPanel() {
  const { client } = useAuth();
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [memberships, setMemberships] = useState<MyMembershipsResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Tools");
  const [conditionSummary, setConditionSummary] = useState("");
  const [description, setDescription] = useState("");
  const [dailyRateRupees, setDailyRateRupees] = useState("500");
  const [depositRupees, setDepositRupees] = useState("1000");
  const [city, setCity] = useState("Bengaluru");
  const [neighborhood, setNeighborhood] = useState("");
  const [pickupAddress, setPickupAddress] = useState("");
  const [latitude, setLatitude] = useState("12.9716");
  const [longitude, setLongitude] = useState("77.5946");
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [deliveryPickup, setDeliveryPickup] = useState(false);
  const [deliveryReturn, setDeliveryReturn] = useState(false);
  const [creating, setCreating] = useState(false);

  const [blockItemId, setBlockItemId] = useState<string | null>(null);
  const [blockStart, setBlockStart] = useState("");
  const [blockEnd, setBlockEnd] = useState("");
  const [blockNotes, setBlockNotes] = useState("");

  const loadOwnerData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [myItems, myMemberships] = await Promise.all([
        client.getMyItems(),
        client.getMyMemberships(),
      ]);
      setItems(myItems);
      setMemberships(myMemberships);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load owner listings.",
      );
    } finally {
      setLoading(false);
    }
  }, [client]);

  useEffect(() => {
    void loadOwnerData();
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client, loadOwnerData]);

  const ownerEntitlement = memberships?.entitlements_by_scope.OWNER;
  const maxActiveListings =
    typeof ownerEntitlement?.entitlements.max_active_listings === "number"
      ? ownerEntitlement.entitlements.max_active_listings
      : null;
  const activeCount = items.filter((item) => item.is_active).length;

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setNotice(null);
    setError(null);
    try {
      const created = await client.createItem({
        title,
        category,
        condition_summary: conditionSummary,
        description,
        daily_rate_paise: Math.round(Number(dailyRateRupees) * 100),
        security_deposit_paise: Math.round(Number(depositRupees || "0") * 100),
        city,
        neighborhood: neighborhood || undefined,
        pickup_address: pickupAddress.trim() || undefined,
        latitude: Number(latitude),
        longitude: Number(longitude),
        allows_self_pickup: true,
        allows_delivery_pickup: deliveryPickup,
        allows_self_return: true,
        allows_delivery_return: deliveryReturn,
      });
      setNotice(`Published "${created.title}" for rent.`);
      setTitle("");
      setConditionSummary("");
      setDescription("");
      setPickupAddress("");
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to create listing.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function toggleActive(item: ItemSummary) {
    setNotice(null);
    setError(null);
    try {
      await client.updateItem(item.id, { is_active: !item.is_active });
      setNotice(
        `${item.title} is now ${!item.is_active ? "Active" : "Paused"}.`,
      );
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update listing.",
      );
    }
  }

  async function handleAddBlock(event: FormEvent, itemId: string) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    try {
      await client.addAvailabilityBlock(itemId, {
        starts_at: new Date(blockStart).toISOString(),
        ends_at: new Date(blockEnd).toISOString(),
        notes: blockNotes || undefined,
      });
      setNotice("Availability block added.");
      setBlockItemId(null);
      setBlockStart("");
      setBlockEnd("");
      setBlockNotes("");
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to add availability block.",
      );
    }
  }

  async function handleDeleteBlock(itemId: string, blockId: string) {
    setNotice(null);
    setError(null);
    try {
      await client.deleteAvailabilityBlock(itemId, blockId);
      setNotice("Availability block removed.");
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to remove block.",
      );
    }
  }

  return (
    <div className="space-y-6">
      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      <Card
        title="Publish Rental-Only Listing"
        subtitle={`Active listings: ${activeCount}${
          maxActiveListings !== null ? ` / ${maxActiveListings}` : ""
        } (${ownerEntitlement?.plan_code ?? "OWNER"})`}
      >
        <form onSubmit={handleCreate} className="grid gap-4 md:grid-cols-2">
          <Input
            label="Item Title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Canon EOS R6 Body"
            required
          />
          <Input
            label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            required
          />
          <Input
            label="Condition Summary"
            value={conditionSummary}
            onChange={(e) => setConditionSummary(e.target.value)}
            placeholder="e.g. Clean optics, minor body scuff"
            required
          />
          <Input
            label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            required
          />
          <Input
            label="Daily Rental Rate (₹)"
            type="number"
            min="1"
            value={dailyRateRupees}
            onChange={(e) => setDailyRateRupees(e.target.value)}
            required
          />
          <Input
            label="Security Deposit (₹)"
            type="number"
            min="0"
            value={depositRupees}
            onChange={(e) => setDepositRupees(e.target.value)}
            required
          />
          <Input
            label="Neighborhood (Optional)"
            value={neighborhood}
            onChange={(e) => setNeighborhood(e.target.value)}
          />
          <div className="md:col-span-2 space-y-3">
            <LocationSearchInput
              label="Search Pickup Location (Optional — OSM Nominatim)"
              cityHint={city}
              onSelectLocation={(match) => {
                setLatitude(String(match.latitude));
                setLongitude(String(match.longitude));
                setPickupAddress(match.display_name);
                if (match.city) setCity(match.city);
                if (match.neighborhood) setNeighborhood(match.neighborhood);
              }}
            />
            <Input
              label="Private Pickup Address (Hidden Until Rental Confirmed)"
              value={pickupAddress}
              onChange={(e) => setPickupAddress(e.target.value)}
              placeholder="Street / apartment / landmark (shared only on confirmed pickup)"
            />
            <AnytimeMap
              tileUrl={mapConfig?.map_tile_url}
              attribution={mapConfig?.map_attribution}
              selectedPin={{
                latitude: Number(latitude) || 12.9716,
                longitude: Number(longitude) || 77.5946,
                label: pickupAddress || "Listing Pickup Pin (Private)",
              }}
              onSelectLocation={({ latitude: latVal, longitude: lngVal }) => {
                setLatitude(String(latVal));
                setLongitude(String(lngVal));
              }}
              heightClassName="h-[260px]"
            />
            <p className="text-xs text-[#5C6873]">
              Privacy protection: exact pickup coordinates and street address
              stay private; public rental discovery displays an approximate area
              marker only.
            </p>
          </div>
          <div className="md:col-span-2">
            <Input
              label="Description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Included accessories, usage notes, pickup instructions..."
              minLength={10}
              required
            />
          </div>

          <div className="space-y-2 rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 md:col-span-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-[#172B40]">
              Fulfillment Preferences (Self-Pickup & Self-Return Always Enabled)
            </p>
            <div className="flex flex-wrap gap-6 text-sm text-[#252B32]">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={deliveryPickup}
                  onChange={(e) => setDeliveryPickup(e.target.checked)}
                />
                Allow optional delivery partner pickup
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={deliveryReturn}
                  onChange={(e) => setDeliveryReturn(e.target.checked)}
                />
                Allow optional delivery partner return
              </label>
            </div>
          </div>

          <div className="md:col-span-2">
            <Button type="submit" variant="accent" disabled={creating}>
              {creating ? "Publishing..." : "Publish Rental Item"}
            </Button>
          </div>
        </form>
      </Card>

      <Card
        title="My Rental Listings"
        subtitle="Manage active status, fulfillment toggles, and unavailable date blocks"
      >
        {loading ? (
          <p className="text-sm text-[#5C6873]">Loading your listings...</p>
        ) : items.length === 0 ? (
          <p className="text-sm text-[#5C6873]">
            You have not published any rental items yet.
          </p>
        ) : (
          <div className="space-y-4">
            {items.map((item) => (
              <div
                key={item.id}
                className="rounded-md border border-[#DCE1E5] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold text-[#172B40]">
                      {item.title}
                    </h3>
                    <p className="text-sm text-[#5C6873]">
                      {item.category} • {item.city} • ₹
                      {(item.daily_rate_paise / 100).toFixed(0)}/day
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={item.is_active ? "success" : "neutral"}>
                      {item.is_active ? "ACTIVE" : "PAUSED"}
                    </Badge>
                    <Button
                      variant="outline"
                      onClick={() => void toggleActive(item)}
                    >
                      {item.is_active ? "Pause" : "Activate"}
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() =>
                        setBlockItemId(
                          blockItemId === item.id ? null : item.id,
                        )
                      }
                    >
                      Block Dates
                    </Button>
                  </div>
                </div>

                {item.availability_blocks.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                      Blocked Windows
                    </p>
                    {item.availability_blocks.map((block) => (
                      <div
                        key={block.id}
                        className="flex items-center justify-between rounded bg-[#F2F4F5] px-3 py-1.5 text-xs text-[#252B32]"
                      >
                        <span>
                          {new Date(block.starts_at).toLocaleString()} →{" "}
                          {new Date(block.ends_at).toLocaleString()} (
                          {block.reason})
                        </span>
                        {block.reason === "OWNER_BLOCK" && (
                          <Button
                            variant="outline"
                            onClick={() =>
                              void handleDeleteBlock(item.id, block.id)
                            }
                          >
                            Remove
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {blockItemId === item.id && (
                  <form
                    onSubmit={(e) => void handleAddBlock(e, item.id)}
                    className="mt-3 grid gap-3 rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 md:grid-cols-3"
                  >
                    <Input
                      label="Block Start"
                      type="datetime-local"
                      value={blockStart}
                      onChange={(e) => setBlockStart(e.target.value)}
                      required
                    />
                    <Input
                      label="Block End"
                      type="datetime-local"
                      value={blockEnd}
                      onChange={(e) => setBlockEnd(e.target.value)}
                      required
                    />
                    <Input
                      label="Notes (Optional)"
                      value={blockNotes}
                      onChange={(e) => setBlockNotes(e.target.value)}
                    />
                    <div className="md:col-span-3">
                      <Button type="submit" variant="primary">
                        Save Availability Block
                      </Button>
                    </div>
                  </form>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
