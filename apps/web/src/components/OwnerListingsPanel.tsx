"use client";

import Link from "next/link";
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
  UploadCloudIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  CategoryAttributeField,
  CategoryNode,
  ItemMediaUploadResult,
  ItemSummary,
  MapRuntimeConfig,
  MyMembershipsResponse,
} from "@anytime/shared-types";

export interface OwnerListingsPanelProps {
  categories?: CategoryNode[];
}

export function OwnerListingsPanel({
  categories: propCategories,
}: OwnerListingsPanelProps) {
  const { client } = useAuth();
  const [categories, setCategories] = useState<CategoryNode[]>(
    propCategories ?? [],
  );
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [memberships, setMemberships] = useState<MyMembershipsResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showCreateForm, setShowCreateForm] = useState(false);

  const [title, setTitle] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [subcategoryId, setSubcategoryId] = useState("");
  const [attributes, setAttributes] = useState<Record<string, string>>({});
  const [conditionSummary, setConditionSummary] = useState("");
  const [description, setDescription] = useState("");
  const [dailyRateRupees, setDailyRateRupees] = useState("500");
  const [hourlyRateRupees, setHourlyRateRupees] = useState("");
  const [weeklyRateRupees, setWeeklyRateRupees] = useState("");
  const [depositRupees, setDepositRupees] = useState("1000");
  const [city, setCity] = useState("");
  const [neighborhood, setNeighborhood] = useState("");
  const [pickupAddress, setPickupAddress] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [deliveryPickup, setDeliveryPickup] = useState(false);
  const [deliveryReturn, setDeliveryReturn] = useState(false);

  const [uploadedPhotos, setUploadedPhotos] = useState<ItemMediaUploadResult[]>(
    [],
  );
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [creating, setCreating] = useState(false);

  const [mediaItemId, setMediaItemId] = useState<string | null>(null);
  const [uploadingItemMediaId, setUploadingItemMediaId] = useState<
    string | null
  >(null);
  const [blockItemId, setBlockItemId] = useState<string | null>(null);
  const [blockStart, setBlockStart] = useState("");
  const [blockEnd, setBlockEnd] = useState("");
  const [blockNotes, setBlockNotes] = useState("");

  useEffect(() => {
    if (propCategories && propCategories.length > 0) {
      setCategories(propCategories);
    }
  }, [propCategories]);

  useEffect(() => {
    if (!categoryId && categories.length > 0) {
      setCategoryId(categories[0].id);
    }
  }, [categories, categoryId]);

  const loadOwnerData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [myItems, myMemberships, fetchedCats] = await Promise.all([
        client.getMyItems(),
        client.getMyMemberships(),
        propCategories && propCategories.length > 0
          ? Promise.resolve(propCategories)
          : client.getCategories().catch(() => []),
      ]);
      setItems(myItems);
      setMemberships(myMemberships);
      if (fetchedCats.length > 0) setCategories(fetchedCats);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load owner listings.",
      );
    } finally {
      setLoading(false);
    }
  }, [client, propCategories]);

  useEffect(() => {
    void loadOwnerData();
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client, loadOwnerData]);

  const selectedCategory =
    categories.find((c) => c.id === categoryId) ?? categories[0] ?? null;
  const selectedSubcategory =
    selectedCategory?.subcategories.find((s) => s.id === subcategoryId) ?? null;

  const attributeFields: CategoryAttributeField[] = [
    ...(selectedCategory?.attribute_schema ?? []),
    ...(selectedSubcategory?.attribute_schema ?? []),
  ];

  const ownerEntitlement = memberships?.entitlements_by_scope.OWNER;
  const maxActiveListings =
    typeof ownerEntitlement?.entitlements.max_active_listings === "number"
      ? ownerEntitlement.entitlements.max_active_listings
      : 3;
  const activeCount = items.filter((item) => item.is_active).length;

  async function handleUploadDraftFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setUploadingPhoto(true);
    setError(null);
    try {
      const results: ItemMediaUploadResult[] = [];
      for (const file of Array.from(files)) {
        const res = await client.uploadListingPhoto(file);
        results.push(res);
      }
      setUploadedPhotos((prev) => [...prev, ...results]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not upload listing photo.",
      );
    } finally {
      setUploadingPhoto(false);
    }
  }

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!latitude || !longitude) {
      setError(
        "Please search your area or click on the map to place the pickup pin.",
      );
      return;
    }
    setCreating(true);
    setNotice(null);
    setError(null);
    try {
      const cleanedAttrs: Record<string, string> = {};
      for (const [k, v] of Object.entries(attributes)) {
        if (v.trim()) cleanedAttrs[k] = v.trim();
      }
      const created = await client.createItem({
        title,
        category: selectedCategory?.name ?? "Other Items",
        category_id: selectedCategory?.id,
        subcategory_id: subcategoryId || undefined,
        attributes: cleanedAttrs,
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
        media: uploadedPhotos.map((u, idx) => ({
          media_url: u.media_url,
          object_key: u.object_key,
          media_type: u.media_type,
          sort_order: idx,
        })),
      });
      setNotice(`Published "${created.title}" to the rental catalog.`);
      setTitle("");
      setConditionSummary("");
      setDescription("");
      setPickupAddress("");
      setAttributes({});
      setUploadedPhotos([]);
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

  async function handleUploadToExistingItem(item: ItemSummary, file: File) {
    setUploadingItemMediaId(item.id);
    setNotice(null);
    setError(null);
    try {
      const uploaded = await client.uploadListingPhoto(file);
      await client.addItemMedia(item.id, {
        media_url: uploaded.media_url,
        object_key: uploaded.object_key,
        media_type: uploaded.media_type,
        sort_order: item.media.length,
      });
      setNotice(`Uploaded photo to ${item.title}.`);
      await loadOwnerData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to upload item photo.",
      );
    } finally {
      setUploadingItemMediaId(null);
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
          <h1 className="text-2xl font-extrabold tracking-tight text-[#242424]">
            Owner Dashboard & Listings
          </h1>
          <p className="mt-1 text-sm text-[#737373]">
            Publish items by category, upload real product photos, configure
            pricing, and manage availability calendars.
          </p>
        </div>
        <Button
          variant={showCreateForm ? "outline" : "primary"}
          onClick={() => setShowCreateForm((prev) => !prev)}
        >
          <PlusIcon size={16} />
          {showCreateForm ? "Close Wizard" : "List a New Item"}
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
          label="Paused Listings"
          value={items.length - activeCount}
          hint="Hidden from public discovery"
          tone="neutral"
          icon={<CalendarIcon size={18} />}
        />
        <StatCard
          label="Active Owner Plan"
          value={ownerEntitlement?.plan_code ?? "OWNER_FREE"}
          hint="Upgrade in Plans tab"
          tone="accent"
          icon={<ShieldCheckIcon size={18} />}
        />
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {showCreateForm && (
        <Card
          title="List Your Item — Step-by-Step"
          subtitle="Self-pickup & self-return are always enabled; exact address stays private until confirmation"
        >
          <form onSubmit={handleCreate} className="space-y-6">
            {/* Step 1: Category & Attributes */}
            <div className="space-y-4">
              <p className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
                1. Category, Subcategory & Specifications
              </p>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-1.5">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                    Main Category
                  </label>
                  <select
                    value={selectedCategory?.id ?? ""}
                    onChange={(e) => {
                      setCategoryId(e.target.value);
                      setSubcategoryId("");
                      setAttributes({});
                    }}
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3.5 py-2 text-sm text-[#242424]"
                    required
                  >
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                    Subcategory (Optional)
                  </label>
                  <select
                    value={subcategoryId}
                    onChange={(e) => setSubcategoryId(e.target.value)}
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3.5 py-2 text-sm text-[#242424]"
                  >
                    <option value="">General {selectedCategory?.name}</option>
                    {(selectedCategory?.subcategories ?? []).map((sub) => (
                      <option key={sub.id} value={sub.id}>
                        {sub.name}
                      </option>
                    ))}
                  </select>
                </div>

                <Input
                  label="Item Title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Sony A7 IV Mirrorless Camera Kit"
                  required
                />
                <Input
                  label="Condition Summary"
                  value={conditionSummary}
                  onChange={(e) => setConditionSummary(e.target.value)}
                  placeholder="Mint condition, 2 batteries & carry bag included"
                  required
                />
                <div className="md:col-span-2">
                  <Input
                    label="Description & Included Accessories"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Full-frame body with 24-70mm lens, charger, and padded case..."
                    required
                  />
                </div>
              </div>

              {attributeFields.length > 0 && (
                <div className="grid gap-3 rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 sm:grid-cols-2 lg:grid-cols-3">
                  {attributeFields.map((field) =>
                    field.type === "select" ? (
                      <div key={field.key} className="space-y-1.5">
                        <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                          {field.label}
                        </label>
                        <select
                          value={attributes[field.key] ?? ""}
                          onChange={(e) =>
                            setAttributes((prev) => ({
                              ...prev,
                              [field.key]: e.target.value,
                            }))
                          }
                          className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                        >
                          <option value="">Select {field.label}</option>
                          {(field.options ?? []).map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      </div>
                    ) : (
                      <Input
                        key={field.key}
                        label={field.label}
                        type={field.type === "number" ? "number" : "text"}
                        value={attributes[field.key] ?? ""}
                        onChange={(e) =>
                          setAttributes((prev) => ({
                            ...prev,
                            [field.key]: e.target.value,
                          }))
                        }
                        placeholder={field.placeholder ?? ""}
                      />
                    ),
                  )}
                </div>
              )}
            </div>

            {/* Step 2: Product Photos */}
            <div className="space-y-3 border-t border-[#EAEAEA] pt-5">
              <p className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
                2. Upload Real Item Photos (Stored Securely on MinIO/S3)
              </p>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-[#E9AD16] bg-[#FFF9E8] p-5 text-center transition hover:bg-[#FFF1BD]/50">
                <UploadCloudIcon size={24} className="text-[#242424]" />
                <span className="mt-2 text-xs font-bold text-[#242424]">
                  {uploadingPhoto
                    ? "Uploading photo..."
                    : "Click to upload JPEG, PNG, or WebP product photos"}
                </span>
                <span className="mt-0.5 text-[11px] text-[#737373]">
                  Clear daylight or neutral-surface photos help renters book
                  with confidence (max 8 MB each)
                </span>
                <input
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => void handleUploadDraftFiles(e.target.files)}
                  className="hidden"
                />
              </label>

              {uploadedPhotos.length > 0 && (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {uploadedPhotos.map((photo, idx) => (
                    <div
                      key={photo.object_key}
                      className="overflow-hidden rounded-xl border border-[#EAEAEA] bg-white p-2"
                    >
                      <div className="aspect-[4/3] overflow-hidden rounded-lg bg-[#FFF9E8]">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={client.resolveMediaUrl(photo.media_url)}
                          alt={`Listing upload ${idx + 1}`}
                          className="h-full w-full object-cover"
                        />
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setUploadedPhotos((prev) =>
                            prev.filter((_, i) => i !== idx),
                          )
                        }
                        className="mt-1.5 w-full text-center text-[11px] font-semibold text-[#B9382C] hover:underline"
                      >
                        Remove Photo
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Step 3: Pricing */}
            <div className="space-y-4 border-t border-[#EAEAEA] pt-5">
              <p className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
                3. Pricing & Security Deposit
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

            {/* Step 4: Privacy-First Location & Fulfillment */}
            <div className="space-y-4 border-t border-[#EAEAEA] pt-5">
              <p className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
                4. Pickup Location (Private Address Protected) & Delivery Options
              </p>
              <div className="grid gap-4 md:grid-cols-2">
                <Input
                  label="City"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Enter city"
                  required
                />
                <Input
                  label="Public Neighborhood / Area"
                  value={neighborhood}
                  onChange={(e) => setNeighborhood(e.target.value)}
                  placeholder="Shown publicly on map"
                />
                <div className="md:col-span-2">
                  <Input
                    label="Exact Handover Address (Hidden Until Confirmed)"
                    value={pickupAddress}
                    onChange={(e) => setPickupAddress(e.target.value)}
                    placeholder="Flat, street, landmark — visible only to confirmed renter & assigned courier"
                  />
                </div>
                <div className="md:col-span-2">
                  <LocationSearchInput
                    label="Search Pickup Neighborhood (OSM Nominatim)"
                    cityHint={city || undefined}
                    placeholder="Search street, area, or city to drop pin"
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
                    center={
                      latitude && longitude
                        ? {
                            latitude: Number(latitude),
                            longitude: Number(longitude),
                          }
                        : undefined
                    }
                    selectedPin={
                      latitude && longitude
                        ? {
                            latitude: Number(latitude),
                            longitude: Number(longitude),
                            label: neighborhood || city || "Pickup Pin",
                          }
                        : null
                    }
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
                  placeholder="Click map or search area"
                  required
                />
                <Input
                  label="Longitude"
                  type="number"
                  step="any"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  placeholder="Click map or search area"
                  required
                />
              </div>

              <div className="flex flex-wrap gap-5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-sm">
                <label className="flex items-center gap-2 font-semibold text-[#242424]">
                  <input type="checkbox" checked disabled />
                  Self-Pickup (Always Enabled)
                </label>
                <label className="flex items-center gap-2 font-semibold text-[#242424]">
                  <input type="checkbox" checked disabled />
                  Self-Return (Always Enabled)
                </label>
                <label className="flex items-center gap-2 text-[#242424]">
                  <input
                    type="checkbox"
                    checked={deliveryPickup}
                    onChange={(e) => setDeliveryPickup(e.target.checked)}
                  />
                  Offer Optional Delivery Pickup
                </label>
                <label className="flex items-center gap-2 text-[#242424]">
                  <input
                    type="checkbox"
                    checked={deliveryReturn}
                    onChange={(e) => setDeliveryReturn(e.target.checked)}
                  />
                  Offer Optional Delivery Return
                </label>
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-[#EAEAEA] pt-4">
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowCreateForm(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                disabled={creating || uploadingPhoto}
              >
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
          description="List your first item using the step-by-step wizard above to start receiving rental requests."
          action={
            <Button variant="primary" onClick={() => setShowCreateForm(true)}>
              <PlusIcon size={15} /> Create First Listing
            </Button>
          }
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {items.map((item) => {
            const firstImage = item.media.find((m) => m.media_type === "IMAGE");
            return (
              <div
                key={item.id}
                className="overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white shadow-card"
              >
                <div className="relative aspect-[4/3] w-full bg-[#FFF9E8]">
                  {firstImage ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={client.resolveMediaUrl(firstImage.media_url)}
                      alt={item.title}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-[#737373]">
                      <CameraIcon size={24} />
                      <span className="text-xs">No owner photos yet</span>
                    </div>
                  )}
                </div>

                <div className="space-y-4 p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={item.is_active ? "success" : "neutral"}>
                          {item.is_active ? "ACTIVE" : "PAUSED"}
                        </Badge>
                        <span className="text-xs font-semibold text-[#737373]">
                          {item.category}
                          {item.subcategory_name
                            ? ` • ${item.subcategory_name}`
                            : ""}
                        </span>
                      </div>
                      <h3 className="mt-1.5 text-lg font-bold text-[#242424]">
                        {item.title}
                      </h3>
                      <p className="mt-0.5 flex items-center gap-1 text-xs text-[#737373]">
                        <MapPinIcon size={12} />
                        {item.neighborhood
                          ? `${item.neighborhood}, ${item.city}`
                          : item.city}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-extrabold text-[#242424]">
                        ₹{(item.daily_rate_paise / 100).toFixed(0)}
                        <span className="text-xs font-normal text-[#737373]">
                          /day
                        </span>
                      </p>
                      <p className="text-xs text-[#737373]">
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
                    <Link
                      href={`/items/${item.id}`}
                      className="inline-flex items-center rounded-lg bg-[#FFF1BD] px-3 py-1.5 text-xs font-semibold text-[#242424] hover:bg-[#F5C542]"
                    >
                      Preview Page
                    </Link>
                  </div>

                  {mediaItemId === item.id && (
                    <div className="space-y-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-xs font-bold uppercase tracking-wide text-[#242424]">
                          Product Photos
                        </p>
                        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#F5C542] px-3 py-1.5 text-xs font-semibold text-[#242424] hover:bg-[#E9AD16]">
                          <UploadCloudIcon size={13} />
                          {uploadingItemMediaId === item.id
                            ? "Uploading..."
                            : "Upload Image"}
                          <input
                            type="file"
                            accept="image/jpeg,image/png,image/webp"
                            className="hidden"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) {
                                void handleUploadToExistingItem(item, file);
                              }
                            }}
                          />
                        </label>
                      </div>
                      {item.media.length > 0 && (
                        <div className="space-y-1.5">
                          {item.media.map((m) => (
                            <div
                              key={m.id}
                              className="flex items-center justify-between gap-2 rounded-lg border border-[#EAEAEA] bg-white px-2.5 py-1.5 text-xs"
                            >
                              <span className="truncate text-[#242424]">
                                {m.media_url}
                              </span>
                              <button
                                type="button"
                                onClick={() =>
                                  void handleRemoveItemMedia(item.id, m.id)
                                }
                                className="inline-flex shrink-0 items-center gap-1 font-semibold text-[#B9382C] hover:underline"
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
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                        Blocked Windows
                      </p>
                      {item.availability_blocks.map((block) => (
                        <div
                          key={block.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-1.5 text-xs"
                        >
                          <span>
                            <Badge tone="neutral">{block.reason}</Badge>{" "}
                            <span className="text-[#242424]">
                              {new Date(block.starts_at).toLocaleDateString()} →{" "}
                              {new Date(block.ends_at).toLocaleDateString()}
                            </span>
                            {block.notes ? ` • ${block.notes}` : ""}
                          </span>
                          {block.reason !== "CONFIRMED_RENTAL" && (
                            <button
                              type="button"
                              className="font-semibold text-[#B9382C] hover:underline"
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
                      className="grid gap-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 sm:grid-cols-2"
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
                          placeholder="Maintenance / personal use"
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
            );
          })}
        </div>
      )}
    </div>
  );
}
