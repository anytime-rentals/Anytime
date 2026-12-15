"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  AnytimeMap,
  Badge,
  Button,
  CalendarIcon,
  CameraIcon,
  Card,
  CardSkeletonGrid,
  EmptyState,
  Input,
  LocationSearchInput,
  MapPinIcon,
  PackageIcon,
  PlusIcon,
  ShieldCheckIcon,
  StatCard,
  TrashIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  ItemSummary,
  MapRuntimeConfig,
  MyMembershipsResponse,
} from "@anytime/shared-types";
import { ListingVisual } from "./ListingVisual";

export function OwnerListingsPanel() {
  const { client } = useAuth();
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [memberships, setMemberships] = useState<MyMembershipsResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showCreateForm, setShowCreateForm] = useState(false);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Camera");
  const [conditionSummary, setConditionSummary] = useState("");
  const [description, setDescription] = useState("");
  const [dailyRateRupees, setDailyRateRupees] = useState("500");
  const [hourlyRateRupees, setHourlyRateRupees] = useState("");
  const [weeklyRateRupees, setWeeklyRateRupees] = useState("");
  const [depositRupees, setDepositRupees] = useState("1000");
  const [city, setCity] = useState("Bengaluru");
  const [neighborhood, setNeighborhood] = useState("");
  const [pickupAddress, setPickupAddress] = useState("");
  const [latitude, setLatitude] = useState("12.9716");
  const [longitude, setLongitude] = useState("77.5946");
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [deliveryPickup, setDeliveryPickup] = useState(false);
  const [deliveryReturn, setDeliveryReturn] = useState(false);
  const [photoUrlDraft, setPhotoUrlDraft] = useState("");
  const [createMediaUrls, setCreateMediaUrls] = useState<string[]>([]);
  const [creating, setCreating] = useState(false);

  const [mediaItemId, setMediaItemId] = useState<string | null>(null);
  const [itemMediaInput, setItemMediaInput] = useState<Record<string, string>>(
    {},
  );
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
      : 3;
  const activeCount = items.filter((item) => item.is_active).length;

  function handleAddDraftPhoto() {
    const trimmed = photoUrlDraft.trim();
    if (!trimmed) return;
    if (!createMediaUrls.includes(trimmed)) {
      setCreateMediaUrls((prev) => [...prev, trimmed]);
    }
    setPhotoUrlDraft("");
  }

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
        hourly_rate_paise: hourlyRateRupees.trim()
          ? Math.round(Number(hourlyRateRupees) * 100)
          : undefined,
        weekly_rate_paise: weeklyRateRupees.trim()
          ? Math.round(Number(weeklyRateRupees) * 100)
          : undefined,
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
        media: createMediaUrls.map((url, idx) => ({
          media_url: url,
          media_type: "IMAGE",
          sort_order: idx,
        })),
      });
      setNotice(`Published "${created.title}" to the rental catalog.`);
      setTitle("");
      setConditionSummary("");
      setDescription("");
      setPickupAddress("");
      setCreateMediaUrls([]);
      setPhotoUrlDraft("");
      setShowCreateForm(false);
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

  async function handleAttachItemMedia(item: ItemSummary) {
    const url = (itemMediaInput[item.id] ?? "").trim();
    if (!url) return;
    setNotice(null);
    setError(null);
    try {
      await client.addItemMedia(item.id, {
        media_url: url,
        media_type: "IMAGE",
        sort_order: item.media.length,
      });
      setItemMediaInput((prev) => ({ ...prev, [item.id]: "" }));
      setNotice(`Added photo to ${item.title}.`);
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to attach photo URL.",
      );
    }
  }

  async function handleRemoveItemMedia(itemId: string, mediaId: string) {
    setNotice(null);
    setError(null);
    try {
      await client.deleteItemMedia(itemId, mediaId);
      setNotice("Listing photo removed.");
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to remove listing photo.",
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
      setBlockItemId(null);
      setBlockStart("");
      setBlockEnd("");
      setBlockNotes("");
      setNotice("Availability block added.");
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
        err instanceof Error
          ? err.message
          : "Failed to remove availability block.",
      );
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#172B40]">
            Owner Inventory & Availability
          </h1>
          <p className="mt-1 text-sm text-[#5C6873]">
            Publish rental-only listings, manage photos, configure optional
            delivery, and block maintenance dates.
          </p>
        </div>
        <Button
          variant={showCreateForm ? "outline" : "accent"}
          onClick={() => setShowCreateForm((prev) => !prev)}
        >
          <PlusIcon size={16} />
          {showCreateForm ? "Close Form" : "Publish New Listing"}
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Active Listings"
          value={`${activeCount} / ${maxActiveListings}`}
          hint="Enforced by active Owner plan"
          tone="primary"
          icon={<PackageIcon size={18} />}
        />
        <StatCard
          label="Paused / Draft"
          value={items.length - activeCount}
          hint="Hidden from public discovery"
          tone="neutral"
          icon={<CalendarIcon size={18} />}
        />
        <StatCard
          label="Active Owner Plan"
          value={ownerEntitlement?.plan_code ?? "OWNER_FREE"}
          hint="Upgrade anytime in Plans tab"
          tone="accent"
          icon={<ShieldCheckIcon size={18} />}
        />
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {showCreateForm && (
        <Card
          title="Publish New Rental Listing"
          subtitle="Self-pickup and self-return are always enabled; delivery legs are optional"
        >
          <form onSubmit={handleCreate} className="space-y-6">
            <div className="space-y-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                1. Gear Details & Condition
              </p>
              <div className="grid gap-4 md:grid-cols-2">
                <Input
                  label="Item Title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Sony A7 IV Mirrorless Camera Kit"
                  required
                />
                <Input
                  label="Category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  placeholder="Camera, Tools, Audio, Camping..."
                  required
                />
                <Input
                  label="Condition Summary"
                  value={conditionSummary}
                  onChange={(e) => setConditionSummary(e.target.value)}
                  placeholder="Like new, 2 batteries & carry bag included"
                  required
                />
                <Input
                  label="Description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Full-frame body with 24-70mm GM lens, clean sensor..."
                  required
                />
              </div>
            </div>

            <div className="space-y-4 border-t border-[#F2F4F5] pt-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                2. Rental Pricing & Security Deposit
              </p>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Input
                  label="Daily Rate (₹)"
                  type="number"
                  min="1"
                  value={dailyRateRupees}
                  onChange={(e) => setDailyRateRupees(e.target.value)}
                  required
                />
                <Input
                  label="Hourly Rate (₹, Optional)"
                  type="number"
                  min="1"
                  value={hourlyRateRupees}
                  onChange={(e) => setHourlyRateRupees(e.target.value)}
                />
                <Input
                  label="Weekly Rate (₹, Optional)"
                  type="number"
                  min="1"
                  value={weeklyRateRupees}
                  onChange={(e) => setWeeklyRateRupees(e.target.value)}
                />
                <Input
                  label="Security Deposit (₹)"
                  type="number"
                  min="0"
                  value={depositRupees}
                  onChange={(e) => setDepositRupees(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-3 border-t border-[#F2F4F5] pt-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                3. Listing Photos (Optional HTTPS Image URLs)
              </p>
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-[240px] flex-1">
                  <Input
                    label="Image URL"
                    value={photoUrlDraft}
                    onChange={(e) => setPhotoUrlDraft(e.target.value)}
                    placeholder="https://images.unsplash.com/..."
                  />
                </div>
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleAddDraftPhoto}
                >
                  <CameraIcon size={15} /> Add Photo
                </Button>
              </div>
              {createMediaUrls.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {createMediaUrls.map((url, idx) => (
                    <div
                      key={`${url}-${idx}`}
                      className="flex items-center gap-2 rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] px-2.5 py-1.5 text-xs"
                    >
                      <span className="max-w-[200px] truncate text-[#172B40]">
                        {url}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          setCreateMediaUrls((prev) =>
                            prev.filter((_, i) => i !== idx),
                          )
                        }
                        className="text-[#B9382C] hover:underline"
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-4 border-t border-[#F2F4F5] pt-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                4. Privacy-First Pickup Location & Delivery Toggles
              </p>
              <div className="grid gap-4 md:grid-cols-2">
                <Input
                  label="City"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  required
                />
                <Input
                  label="Public Neighborhood / Area"
                  value={neighborhood}
                  onChange={(e) => setNeighborhood(e.target.value)}
                  placeholder="Indiranagar (shown publicly)"
                />
                <div className="md:col-span-2">
                  <Input
                    label="Exact Handover Address (Private Until Confirmed)"
                    value={pickupAddress}
                    onChange={(e) => setPickupAddress(e.target.value)}
                    placeholder="Flat 4B, 12th Main, Indiranagar — hidden from public search"
                  />
                </div>
                <div className="md:col-span-2">
                  <LocationSearchInput
                    label="Search Pickup Area (Nominatim Geocoder)"
                    cityHint={city || undefined}
                    placeholder="Search neighborhood or landmark to drop pin"
                    onSelectLocation={(match) => {
                      setLatitude(String(match.latitude));
                      setLongitude(String(match.longitude));
                      if (match.city) setCity(match.city);
                      if (match.neighborhood && !neighborhood) {
                        setNeighborhood(match.neighborhood);
                      }
                    }}
                  />
                </div>
                <div className="md:col-span-2">
                  <AnytimeMap
                    tileUrl={mapConfig?.map_tile_url}
                    attribution={mapConfig?.map_attribution}
                    center={{
                      latitude: Number(latitude) || 12.9716,
                      longitude: Number(longitude) || 77.5946,
                    }}
                    selectedPin={{
                      latitude: Number(latitude) || 12.9716,
                      longitude: Number(longitude) || 77.5946,
                      label:
                        neighborhood || city || "Listing Pickup Location Pin",
                    }}
                    onSelectLocation={({
                      latitude: latVal,
                      longitude: lngVal,
                    }) => {
                      setLatitude(String(latVal));
                      setLongitude(String(lngVal));
                    }}
                    heightClassName="h-[240px]"
                  />
                </div>
                <Input
                  label="Latitude"
                  type="number"
                  step="any"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  required
                />
                <Input
                  label="Longitude"
                  type="number"
                  step="any"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  required
                />
              </div>

              <div className="flex flex-wrap gap-5 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3.5 text-sm">
                <label className="flex items-center gap-2 font-medium text-[#172B40]">
                  <input type="checkbox" checked disabled />
                  Self-Pickup (Always Enabled)
                </label>
                <label className="flex items-center gap-2 font-medium text-[#172B40]">
                  <input type="checkbox" checked disabled />
                  Self-Return (Always Enabled)
                </label>
                <label className="flex items-center gap-2 text-[#252B32]">
                  <input
                    type="checkbox"
                    checked={deliveryPickup}
                    onChange={(e) => setDeliveryPickup(e.target.checked)}
                  />
                  Offer Optional Delivery Pickup
                </label>
                <label className="flex items-center gap-2 text-[#252B32]">
                  <input
                    type="checkbox"
                    checked={deliveryReturn}
                    onChange={(e) => setDeliveryReturn(e.target.checked)}
                  />
                  Offer Optional Delivery Return
                </label>
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-[#F2F4F5] pt-4">
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowCreateForm(false)}
              >
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={creating}>
                {creating ? "Publishing..." : "Publish Rental Listing"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {loading ? (
        <CardSkeletonGrid count={4} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<PackageIcon size={22} />}
          title="No Owner Listings Yet"
          description="Publish your first rental item above to accept local rental requests and earn from idle gear."
          action={
            <Button variant="accent" onClick={() => setShowCreateForm(true)}>
              <PlusIcon size={15} /> Create First Listing
            </Button>
          }
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {items.map((item) => (
            <div
              key={item.id}
              className="overflow-hidden rounded-xl border border-[#DCE1E5] bg-white shadow-card"
            >
              <ListingVisual item={item} heightClass="h-44" />
              <div className="space-y-4 p-5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <Badge tone={item.is_active ? "success" : "neutral"}>
                        {item.is_active ? "ACTIVE" : "PAUSED"}
                      </Badge>
                      <span className="text-xs font-medium text-[#5C6873]">
                        {item.category}
                      </span>
                    </div>
                    <h3 className="mt-1.5 text-lg font-bold text-[#172B40]">
                      {item.title}
                    </h3>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-[#5C6873]">
                      <MapPinIcon size={12} />
                      {item.neighborhood
                        ? `${item.neighborhood}, ${item.city}`
                        : item.city}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-lg font-bold text-[#172B40]">
                      ₹{(item.daily_rate_paise / 100).toFixed(0)}
                      <span className="text-xs font-normal text-[#5C6873]">
                        /day
                      </span>
                    </p>
                    <p className="text-xs text-[#5C6873]">
                      Deposit ₹{(item.security_deposit_paise / 100).toFixed(0)}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void toggleActive(item)}
                  >
                    {item.is_active ? "Pause Listing" : "Activate Listing"}
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setMediaItemId(mediaItemId === item.id ? null : item.id)
                    }
                  >
                    <CameraIcon size={14} /> Photos ({item.media.length})
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setBlockItemId(blockItemId === item.id ? null : item.id)
                    }
                  >
                    <CalendarIcon size={14} /> Block Dates (
                    {item.availability_blocks.length})
                  </Button>
                </div>

                {mediaItemId === item.id && (
                  <div className="space-y-3 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3.5">
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#34495E]">
                      Manage Listing Photos
                    </p>
                    <div className="flex flex-wrap items-end gap-2">
                      <div className="min-w-[200px] flex-1">
                        <Input
                          label="New Image URL"
                          value={itemMediaInput[item.id] ?? ""}
                          onChange={(e) =>
                            setItemMediaInput((prev) => ({
                              ...prev,
                              [item.id]: e.target.value,
                            }))
                          }
                          placeholder="https://..."
                        />
                      </div>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => void handleAttachItemMedia(item)}
                      >
                        Attach Photo
                      </Button>
                    </div>
                    {item.media.length > 0 && (
                      <div className="space-y-1.5">
                        {item.media.map((m) => (
                          <div
                            key={m.id}
                            className="flex items-center justify-between gap-2 rounded-lg border border-[#DCE1E5] bg-white px-2.5 py-1.5 text-xs"
                          >
                            <span className="truncate text-[#34495E]">
                              {m.media_url}
                            </span>
                            <button
                              type="button"
                              onClick={() =>
                                void handleRemoveItemMedia(item.id, m.id)
                              }
                              className="inline-flex items-center gap-1 text-[#B9382C] hover:underline"
                            >
                              <TrashIcon size={12} /> Remove
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {item.availability_blocks.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#5C6873]">
                      Scheduled Blocks
                    </p>
                    {item.availability_blocks.map((block) => (
                      <div
                        key={block.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#DCE1E5] bg-[#F8FAFB] px-3 py-1.5 text-xs"
                      >
                        <span>
                          <Badge tone="neutral">{block.reason}</Badge>{" "}
                          <span className="text-[#34495E]">
                            {new Date(block.starts_at).toLocaleDateString()} →{" "}
                            {new Date(block.ends_at).toLocaleDateString()}
                          </span>
                          {block.notes ? ` • ${block.notes}` : ""}
                        </span>
                        {block.reason !== "CONFIRMED_RENTAL" && (
                          <button
                            type="button"
                            className="font-medium text-[#B9382C] hover:underline"
                            onClick={() =>
                              void handleDeleteBlock(item.id, block.id)
                            }
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {blockItemId === item.id && (
                  <form
                    onSubmit={(e) => void handleAddBlock(e, item.id)}
                    className="grid gap-3 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3.5 sm:grid-cols-2"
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
                    <div className="sm:col-span-2">
                      <Input
                        label="Notes (Optional)"
                        value={blockNotes}
                        onChange={(e) => setBlockNotes(e.target.value)}
                        placeholder="Maintenance / personal shoot"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Button type="submit" size="sm" variant="primary">
                        Save Availability Block
                      </Button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
