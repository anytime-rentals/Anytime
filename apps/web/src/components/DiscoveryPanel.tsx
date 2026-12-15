"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  AnytimeMap,
  Badge,
  Button,
  CalendarIcon,
  Card,
  CardSkeletonGrid,
  EmptyState,
  Input,
  ListIcon,
  LocationSearchInput,
  MapIcon,
  MapPinIcon,
  Modal,
  PackageIcon,
  SearchIcon,
  ShieldCheckIcon,
  SlidersIcon,
  StarIcon,
  TruckIcon,
  useAuth,
  type AnytimeMapMarker,
} from "@anytime/design-system";
import type {
  DeliveryQuote,
  FulfillmentMode,
  ItemSummary,
  MapRuntimeConfig,
  RentalReview,
} from "@anytime/shared-types";
import { ListingVisual } from "./ListingVisual";

const CATEGORY_PRESETS = [
  { label: "All Gear", value: "" },
  { label: "Cameras", value: "Camera" },
  { label: "Audio", value: "Audio" },
  { label: "Power Tools", value: "Tools" },
  { label: "Camping", value: "Camping" },
  { label: "Electronics", value: "Electronics" },
];

export function DiscoveryPanel({
  onRequestCreated,
}: {
  onRequestCreated?: () => void;
}) {
  const { user, client } = useAuth();
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<ItemSummary | null>(null);
  const [galleryIndex, setGalleryIndex] = useState(0);
  const [itemReviews, setItemReviews] = useState<RentalReview[]>([]);
  const [loadingReviews, setLoadingReviews] = useState(false);

  const [queryText, setQueryText] = useState("");
  const [city, setCity] = useState("");
  const [category, setCategory] = useState("");
  const [maxDailyRupees, setMaxDailyRupees] = useState("");
  const [deliveryOnly, setDeliveryOnly] = useState(false);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(false);
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [radiusKm, setRadiusKm] = useState("15");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [viewMode, setViewMode] = useState<"SPLIT" | "MAP" | "LIST">("SPLIT");
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [userGps, setUserGps] = useState<{
    latitude: number;
    longitude: number;
  } | null>(null);
  const [geoNotice, setGeoNotice] = useState<string | null>(null);

  const [reqStartAt, setReqStartAt] = useState("");
  const [reqEndAt, setReqEndAt] = useState("");
  const [reqDailyRupees, setReqDailyRupees] = useState("");
  const [reqDepositRupees, setReqDepositRupees] = useState("");
  const [reqPickupMode, setReqPickupMode] = useState<FulfillmentMode>("SELF");
  const [reqReturnMode, setReqReturnMode] = useState<FulfillmentMode>("SELF");
  const [reqDeliveryAddress, setReqDeliveryAddress] = useState("");
  const [reqDeliveryLat, setReqDeliveryLat] = useState("");
  const [reqDeliveryLng, setReqDeliveryLng] = useState("");
  const [deliveryQuote, setDeliveryQuote] = useState<DeliveryQuote | null>(
    null,
  );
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
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client]);

  useEffect(() => {
    if (!selectedItem) return;
    setGalleryIndex(0);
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
    setLoadingReviews(true);
    void client
      .getItemReviews(selectedItem.id)
      .then(setItemReviews)
      .catch(() => setItemReviews([]))
      .finally(() => setLoadingReviews(false));
  }, [client, selectedItem]);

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
        proposed_deposit_paise: Math.round(
          Number(reqDepositRupees || "0") * 100,
        ),
        pickup_mode: reqPickupMode,
        return_mode: reqReturnMode,
        delivery_address: reqDeliveryAddress || undefined,
        delivery_latitude: hasCoords ? Number(reqDeliveryLat) : undefined,
        delivery_longitude: hasCoords ? Number(reqDeliveryLng) : undefined,
        initial_message: reqMessage || undefined,
      });
      setReqNotice("Rental request sent! Opening Negotiations...");
      setReqMessage("");
      setSelectedItem(null);
      onRequestCreated?.();
    } catch (err) {
      setReqError(
        err instanceof Error ? err.message : "Failed to send rental request.",
      );
    } finally {
      setReqSubmitting(false);
    }
  }

  function handleUseBrowserLocation() {
    setGeoNotice(null);
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGeoNotice(
        "Browser geolocation is unavailable; enter coordinates or search an area.",
      );
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const nextLat = Number(pos.coords.latitude.toFixed(6));
        const nextLng = Number(pos.coords.longitude.toFixed(6));
        setUserGps({ latitude: nextLat, longitude: nextLng });
        setLat(String(nextLat));
        setLng(String(nextLng));
      },
      (geoErr) => {
        setGeoNotice(
          geoErr.code === geoErr.PERMISSION_DENIED
            ? "Location permission denied. You can still search by neighborhood or browse the map."
            : "Could not read GPS location. Try area search or Bengaluru Center.",
        );
      },
      { enableHighAccuracy: false, timeout: 8000 },
    );
  }

  function handleClearFilters() {
    setQueryText("");
    setCity("");
    setCategory("");
    setMaxDailyRupees("");
    setDeliveryOnly(false);
    setLat("");
    setLng("");
    setRadiusKm("15");
    setStartAt("");
    setEndAt("");
    setUserGps(null);
    setGeoNotice(null);
  }

  const visibleItems = deliveryOnly
    ? items.filter(
        (i) => i.allows_delivery_pickup || i.allows_delivery_return,
      )
    : items;

  const discoveryMarkers: AnytimeMapMarker[] = visibleItems.map((item) => ({
    id: item.id,
    latitude: item.latitude,
    longitude: item.longitude,
    title: `${item.title} — ₹${(item.daily_rate_paise / 100).toFixed(0)}/day`,
    subtitle: `${item.category} • ${item.neighborhood ?? item.city} (Approx. area)`,
    badge: item.is_approximate_location ? "APPROX AREA" : "LISTING",
    color: selectedItem?.id === item.id ? "#D99A36" : "#172B40",
    onSelect: (markerId) => {
      const found = items.find((i) => i.id === markerId);
      if (found) setSelectedItem(found);
    },
  }));

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void runSearch();
  }

  const estimatedDays = (() => {
    if (!reqStartAt || !reqEndAt) return 1;
    const ms = new Date(reqEndAt).getTime() - new Date(reqStartAt).getTime();
    if (!Number.isFinite(ms) || ms <= 0) return 1;
    return Math.max(1, Math.ceil(ms / (1000 * 60 * 60 * 24)));
  })();

  const estimatedBaseTotal =
    Math.max(0, Number(reqDailyRupees || "0")) * estimatedDays;
  const avgReviewScore =
    itemReviews.length > 0
      ? (
          itemReviews.reduce((acc, r) => acc + r.overall_rating, 0) /
          itemReviews.length
        ).toFixed(1)
      : null;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-[#DCE1E5] bg-white p-5 shadow-card sm:p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-[#D99A36]/15 px-3 py-1 text-[11px] font-semibold text-[#8A5B12]">
              <ShieldCheckIcon size={13} /> Rental-Only Peer Marketplace
            </div>
            <h1 className="mt-2.5 text-2xl font-bold tracking-tight text-[#172B40] sm:text-3xl">
              Rent verified gear & equipment nearby
            </h1>
            <p className="mt-1 text-sm text-[#5C6873]">
              Self-pickup and self-return are always available. Add optional
              doorstep delivery independently per leg.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={deliveryOnly ? "accent" : "outline"}
              size="sm"
              onClick={() => setDeliveryOnly((prev) => !prev)}
            >
              <TruckIcon size={14} />
              Delivery Optional Only
            </Button>
            <Button
              variant={showAdvancedFilters ? "primary" : "outline"}
              size="sm"
              onClick={() => setShowAdvancedFilters((prev) => !prev)}
            >
              <SlidersIcon size={14} />
              {showAdvancedFilters ? "Hide Filters" : "More Filters"}
            </Button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid gap-3 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3 md:grid-cols-12">
            <div className="md:col-span-5">
              <Input
                label="What do you need?"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder="Camera body, cordless drill, studio light..."
              />
            </div>
            <div className="md:col-span-3">
              <Input
                label="City"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g. Bengaluru"
              />
            </div>
            <div className="md:col-span-2">
              <Input
                label="Max ₹/Day"
                type="number"
                min="0"
                value={maxDailyRupees}
                onChange={(e) => setMaxDailyRupees(e.target.value)}
                placeholder="Any"
              />
            </div>
            <div className="flex items-end gap-2 md:col-span-2">
              <Button type="submit" variant="primary" className="w-full">
                <SearchIcon size={15} />
                Search
              </Button>
            </div>
          </div>

          <div className="no-scrollbar flex items-center gap-2 overflow-x-auto pb-1">
            {CATEGORY_PRESETS.map((preset) => {
              const active =
                category.toLowerCase() === preset.value.toLowerCase();
              return (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setCategory(preset.value)}
                  className={`shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "border-[#172B40] bg-[#172B40] text-white"
                      : "border-[#DCE1E5] bg-white text-[#34495E] hover:border-[#C6CDD4] hover:bg-[#F8FAFB]"
                  }`}
                >
                  {preset.label}
                </button>
              );
            })}
            {(queryText ||
              city ||
              category ||
              maxDailyRupees ||
              deliveryOnly ||
              lat ||
              startAt) && (
              <button
                type="button"
                onClick={handleClearFilters}
                className="shrink-0 px-2 text-xs font-medium text-[#5C6873] underline-offset-2 hover:text-[#172B40] hover:underline"
              >
                Clear all
              </button>
            )}
          </div>

          {showAdvancedFilters && (
            <div className="grid gap-3 rounded-xl border border-[#DCE1E5] bg-white p-4 md:grid-cols-4">
              <Input
                label="Category Filter"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                placeholder="Custom category..."
              />
              <Input
                label="Radius (km)"
                type="number"
                min="1"
                value={radiusKm}
                onChange={(e) => setRadiusKm(e.target.value)}
              />
              <Input
                label="Available From"
                type="datetime-local"
                value={startAt}
                onChange={(e) => setStartAt(e.target.value)}
              />
              <Input
                label="Available To"
                type="datetime-local"
                value={endAt}
                onChange={(e) => setEndAt(e.target.value)}
              />
              <div className="md:col-span-4">
                <LocationSearchInput
                  label="Search Neighborhood or City (Deliberate Nominatim Search)"
                  cityHint={city || undefined}
                  placeholder="e.g. Indiranagar, Bengaluru"
                  onSelectLocation={(match) => {
                    setLat(String(match.latitude));
                    setLng(String(match.longitude));
                    setUserGps({
                      latitude: match.latitude,
                      longitude: match.longitude,
                    });
                    if (match.city && !city) {
                      setCity(match.city);
                    }
                  }}
                />
              </div>
              <div className="flex flex-wrap items-center gap-2 md:col-span-4">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleUseBrowserLocation}
                >
                  <MapPinIcon size={14} /> Use My GPS Location
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setLat("12.9716");
                    setLng("77.5946");
                    setCity("Bengaluru");
                  }}
                >
                  Center on Bengaluru (12.97, 77.59)
                </Button>
                <span className="text-xs text-[#5C6873]">
                  Approximate listing areas protect owner privacy until rental
                  confirmation.
                </span>
              </div>
            </div>
          )}
        </form>

        {geoNotice && (
          <Alert tone="info" className="mt-3">
            {geoNotice}
          </Alert>
        )}
      </section>

      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <CardSkeletonGrid count={6} />
      ) : visibleItems.length === 0 ? (
        <EmptyState
          icon={<PackageIcon size={22} />}
          title="No Matching Rental Items"
          description="No active listings matched your current filters. Clear filters, widen your search radius, or switch to Owner mode to publish a new listing."
          action={
            <Button variant="outline" onClick={handleClearFilters}>
              Reset Discovery Filters
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-[#172B40]">
                {visibleItems.length} rental listing
                {visibleItems.length === 1 ? "" : "s"} available
                {total > visibleItems.length ? ` (of ${total} matched)` : ""}
              </p>
              <p className="text-xs text-[#5C6873]">
                Approximate locations shown publicly; exact handover addresses
                unlock upon Rental Confirmation.
              </p>
            </div>
            <div
              role="group"
              aria-label="Discovery View Mode"
              className="inline-flex rounded-xl border border-[#DCE1E5] bg-white p-1 shadow-xs"
            >
              <button
                type="button"
                onClick={() => setViewMode("SPLIT")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  viewMode === "SPLIT"
                    ? "bg-[#172B40] text-white"
                    : "text-[#34495E] hover:bg-[#F2F4F5]"
                }`}
              >
                Split
              </button>
              <button
                type="button"
                onClick={() => setViewMode("LIST")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  viewMode === "LIST"
                    ? "bg-[#172B40] text-white"
                    : "text-[#34495E] hover:bg-[#F2F4F5]"
                }`}
              >
                <ListIcon size={13} /> List
              </button>
              <button
                type="button"
                onClick={() => setViewMode("MAP")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  viewMode === "MAP"
                    ? "bg-[#172B40] text-white"
                    : "text-[#34495E] hover:bg-[#F2F4F5]"
                }`}
              >
                <MapIcon size={13} /> Map
              </button>
            </div>
          </div>

          <div
            className={
              viewMode === "SPLIT"
                ? "grid items-start gap-6 lg:grid-cols-12"
                : "space-y-4"
            }
          >
            {viewMode !== "MAP" && (
              <div
                className={
                  viewMode === "SPLIT"
                    ? "grid gap-4 sm:grid-cols-2 lg:col-span-7"
                    : "grid gap-5 sm:grid-cols-2 lg:grid-cols-3"
                }
              >
                {visibleItems.map((item) => {
                  const isSelected = selectedItem?.id === item.id;
                  return (
                    <article
                      key={item.id}
                      onClick={() => setSelectedItem(item)}
                      className={`group flex cursor-pointer flex-col overflow-hidden rounded-xl border bg-white shadow-card transition duration-150 hover:-translate-y-0.5 hover:shadow-card-hover ${
                        isSelected
                          ? "border-[#172B40] ring-2 ring-[#D99A36]/50"
                          : "border-[#DCE1E5]"
                      }`}
                    >
                      <ListingVisual item={item} heightClass="h-44" />
                      <div className="flex flex-1 flex-col justify-between p-4">
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                                {item.category}
                              </p>
                              <h3 className="mt-0.5 truncate text-base font-semibold text-[#172B40]">
                                {item.title}
                              </h3>
                            </div>
                            {item.distance_km != null && (
                              <Badge tone="neutral">
                                {item.distance_km} km
                              </Badge>
                            )}
                          </div>

                          <p className="mt-1 flex items-center gap-1 text-xs text-[#5C6873]">
                            <MapPinIcon size={12} />
                            <span className="truncate">
                              {item.neighborhood
                                ? `${item.neighborhood}, ${item.city}`
                                : item.city}
                            </span>
                          </p>

                          <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-[#34495E]">
                            {item.description}
                          </p>

                          <div className="mt-3 flex flex-wrap gap-1.5">
                            <Badge tone="success">Self Pickup/Return</Badge>
                            {(item.allows_delivery_pickup ||
                              item.allows_delivery_return) && (
                              <Badge tone="accent">Delivery Optional</Badge>
                            )}
                          </div>
                        </div>

                        <div className="mt-4 flex items-center justify-between border-t border-[#F2F4F5] pt-3">
                          <div>
                            <p className="text-base font-bold text-[#172B40]">
                              ₹{(item.daily_rate_paise / 100).toFixed(0)}
                              <span className="text-xs font-normal text-[#5C6873]">
                                {" "}
                                / day
                              </span>
                            </p>
                            <p className="text-[11px] text-[#5C6873]">
                              Deposit ₹
                              {(item.security_deposit_paise / 100).toFixed(0)}
                            </p>
                          </div>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedItem(item);
                            }}
                          >
                            View & Request
                          </Button>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}

            {viewMode !== "LIST" && (
              <div
                className={
                  viewMode === "SPLIT"
                    ? "lg:sticky lg:top-24 lg:col-span-5"
                    : "w-full"
                }
              >
                <Card
                  title="Nearby Availability Map"
                  subtitle="Click any marker to inspect gear & start a negotiation"
                >
                  <AnytimeMap
                    tileUrl={mapConfig?.map_tile_url}
                    attribution={mapConfig?.map_attribution}
                    markers={discoveryMarkers}
                    userLocation={
                      userGps
                        ? {
                            latitude: userGps.latitude,
                            longitude: userGps.longitude,
                            label: "Your Search Location",
                          }
                        : null
                    }
                    heightClassName={
                      viewMode === "MAP"
                        ? "h-[460px] sm:h-[540px]"
                        : "h-[380px] lg:h-[520px]"
                    }
                  />
                </Card>
              </div>
            )}
          </div>
        </div>
      )}

      <Modal
        open={Boolean(selectedItem)}
        onClose={() => setSelectedItem(null)}
        title={selectedItem?.title ?? "Listing Details"}
        subtitle={
          selectedItem
            ? `${selectedItem.category} • Owner: ${selectedItem.owner.full_name} • ${
                selectedItem.neighborhood
                  ? `${selectedItem.neighborhood}, ${selectedItem.city}`
                  : selectedItem.city
              }`
            : undefined
        }
        maxWidth="2xl"
        headerExtra={
          selectedItem ? (
            <Badge tone="primary">
              ₹{(selectedItem.daily_rate_paise / 100).toFixed(0)}/day
            </Badge>
          ) : undefined
        }
      >
        {selectedItem && (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-6">
              <div>
                <ListingVisual
                  item={selectedItem}
                  selectedIndex={galleryIndex}
                  heightClass="h-60 rounded-xl"
                />
                {selectedItem.media.filter((m) => m.media_type === "IMAGE")
                  .length > 1 && (
                  <div className="mt-2.5 flex gap-2 overflow-x-auto pb-1">
                    {selectedItem.media
                      .filter((m) => m.media_type === "IMAGE")
                      .map((m, idx) => (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => setGalleryIndex(idx)}
                          className={`h-14 w-20 shrink-0 overflow-hidden rounded-lg border transition ${
                            galleryIndex === idx
                              ? "border-[#172B40] ring-2 ring-[#D99A36]"
                              : "border-[#DCE1E5] opacity-80 hover:opacity-100"
                          }`}
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={m.media_url}
                            alt={`${selectedItem.title} view ${idx + 1}`}
                            className="h-full w-full object-cover"
                          />
                        </button>
                      ))}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-3 gap-2.5 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3 text-center">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                    Daily Rate
                  </p>
                  <p className="mt-0.5 text-base font-bold text-[#172B40]">
                    ₹{(selectedItem.daily_rate_paise / 100).toFixed(0)}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                    Deposit
                  </p>
                  <p className="mt-0.5 text-base font-bold text-[#172B40]">
                    ₹{(selectedItem.security_deposit_paise / 100).toFixed(0)}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C6873]">
                    Condition
                  </p>
                  <p className="mt-0.5 truncate text-xs font-semibold text-[#1E7E4E]">
                    {selectedItem.condition_summary}
                  </p>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                  Item Description
                </h4>
                <p className="mt-1.5 text-sm leading-relaxed text-[#252B32]">
                  {selectedItem.description}
                </p>
              </div>

              <div className="rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-3.5 text-xs text-[#34495E]">
                <p className="flex items-center gap-1.5 font-semibold text-[#172B40]">
                  <MapPinIcon size={14} /> Privacy & Handover Location
                </p>
                <p className="mt-1 leading-relaxed text-[#5C6873]">
                  Area shown:{" "}
                  {selectedItem.neighborhood
                    ? `${selectedItem.neighborhood}, ${selectedItem.city}`
                    : selectedItem.city}
                  . Exact pickup address is shared strictly after both parties
                  confirm the rental agreement.
                </p>
              </div>

              {selectedItem.availability_blocks.length > 0 && (
                <div>
                  <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                    <CalendarIcon size={13} /> Unavailable / Reserved Windows
                  </h4>
                  <div className="mt-2 space-y-1.5">
                    {selectedItem.availability_blocks.map((blk) => (
                      <div
                        key={blk.id}
                        className="flex items-center justify-between rounded-lg border border-[#DCE1E5] bg-white px-3 py-1.5 text-xs"
                      >
                        <Badge tone="neutral">{blk.reason}</Badge>
                        <span className="text-[#5C6873]">
                          {new Date(blk.starts_at).toLocaleDateString()} →{" "}
                          {new Date(blk.ends_at).toLocaleDateString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <div className="flex items-center justify-between">
                  <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#34495E]">
                    <StarIcon size={13} /> Post-Rental Reviews
                  </h4>
                  {avgReviewScore && (
                    <Badge tone="accent">
                      {avgReviewScore} / 5 ({itemReviews.length})
                    </Badge>
                  )}
                </div>
                {loadingReviews ? (
                  <p className="mt-2 text-xs text-[#5C6873]">
                    Loading verified reviews...
                  </p>
                ) : itemReviews.length === 0 ? (
                  <p className="mt-2 text-xs text-[#5C6873]">
                    No public reviews yet for this listing.
                  </p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {itemReviews.slice(0, 4).map((rev) => (
                      <div
                        key={rev.id}
                        className="rounded-lg border border-[#DCE1E5] bg-white p-3 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#172B40]">
                            {rev.reviewer_name}
                          </span>
                          <span className="font-semibold text-[#B57514]">
                            {rev.overall_rating}/5 ★
                          </span>
                        </div>
                        <p className="mt-1 text-[#34495E]">{rev.comment}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="lg:col-span-6">
              {selectedItem.owner_id !== user?.id ? (
                <form
                  onSubmit={handleCreateRequest}
                  className="space-y-4 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-4"
                >
                  <div className="border-b border-[#DCE1E5] pb-3">
                    <h3 className="text-base font-bold text-[#172B40]">
                      Request & Propose Terms
                    </h3>
                    <p className="text-xs text-[#5C6873]">
                      Negotiate rate, dates, and independent pickup/return
                      preferences.
                    </p>
                  </div>

                  {reqNotice && <Alert tone="success">{reqNotice}</Alert>}
                  {reqError && <Alert tone="error">{reqError}</Alert>}

                  <div className="grid gap-3 sm:grid-cols-2">
                    <Input
                      label="Start Date & Time"
                      type="datetime-local"
                      value={reqStartAt}
                      onChange={(e) => setReqStartAt(e.target.value)}
                      required
                    />
                    <Input
                      label="End Date & Time"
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
                      label="Security Deposit (₹)"
                      type="number"
                      min="0"
                      value={reqDepositRupees}
                      onChange={(e) => setReqDepositRupees(e.target.value)}
                      required
                    />
                    <div className="space-y-1.5">
                      <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#34495E]">
                        Pickup Mode
                      </label>
                      <select
                        value={reqPickupMode}
                        onChange={(e) =>
                          setReqPickupMode(e.target.value as FulfillmentMode)
                        }
                        className="w-full rounded-lg border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32] focus:border-[#172B40] focus:outline-none"
                      >
                        <option value="SELF">SELF (Free Handover)</option>
                        {selectedItem.allows_delivery_pickup && (
                          <option value="DELIVERY">
                            DELIVERY (Partner Courier)
                          </option>
                        )}
                      </select>
                    </div>
                    <div className="space-y-1.5">
                      <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#34495E]">
                        Return Mode
                      </label>
                      <select
                        value={reqReturnMode}
                        onChange={(e) =>
                          setReqReturnMode(e.target.value as FulfillmentMode)
                        }
                        className="w-full rounded-lg border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32] focus:border-[#172B40] focus:outline-none"
                      >
                        <option value="SELF">SELF (Free Return)</option>
                        {selectedItem.allows_delivery_return && (
                          <option value="DELIVERY">
                            DELIVERY (Partner Return)
                          </option>
                        )}
                      </select>
                    </div>
                  </div>

                  {(reqPickupMode === "DELIVERY" ||
                    reqReturnMode === "DELIVERY") && (
                    <div className="space-y-3 rounded-xl border border-[#DCE1E5] bg-white p-3.5">
                      <p className="text-xs font-semibold text-[#172B40]">
                        Optional Delivery Pin & Address
                      </p>
                      <LocationSearchInput
                        label="Search Delivery Address (Nominatim)"
                        cityHint={selectedItem.city}
                        placeholder="Search dropoff/pickup location"
                        onSelectLocation={(match) => {
                          setReqDeliveryAddress(match.display_name);
                          setReqDeliveryLat(String(match.latitude));
                          setReqDeliveryLng(String(match.longitude));
                        }}
                      />
                      <Input
                        label="Delivery Address (Manual Entry Always Supported)"
                        value={reqDeliveryAddress}
                        onChange={(e) => setReqDeliveryAddress(e.target.value)}
                        placeholder="Street, neighborhood, landmark"
                        required
                      />
                      <AnytimeMap
                        tileUrl={mapConfig?.map_tile_url}
                        attribution={mapConfig?.map_attribution}
                        center={{
                          latitude:
                            Number(reqDeliveryLat) || selectedItem.latitude,
                          longitude:
                            Number(reqDeliveryLng) || selectedItem.longitude,
                        }}
                        markers={[
                          {
                            id: `${selectedItem.id}-approx`,
                            latitude: selectedItem.latitude,
                            longitude: selectedItem.longitude,
                            title: selectedItem.title,
                            subtitle: "Approximate item pickup area",
                            badge: "APPROX ITEM AREA",
                            color: "#172B40",
                          },
                        ]}
                        selectedPin={
                          reqDeliveryLat && reqDeliveryLng
                            ? {
                                latitude: Number(reqDeliveryLat),
                                longitude: Number(reqDeliveryLng),
                                label: reqDeliveryAddress || "Delivery Pin",
                              }
                            : null
                        }
                        onSelectLocation={({
                          latitude: latVal,
                          longitude: lngVal,
                        }) => {
                          setReqDeliveryLat(String(latVal));
                          setReqDeliveryLng(String(lngVal));
                        }}
                        heightClassName="h-[200px]"
                      />
                      <div className="grid gap-2 sm:grid-cols-2">
                        <Input
                          label="Delivery Lat"
                          type="number"
                          step="any"
                          value={reqDeliveryLat}
                          onChange={(e) => setReqDeliveryLat(e.target.value)}
                        />
                        <Input
                          label="Delivery Lng"
                          type="number"
                          step="any"
                          value={reqDeliveryLng}
                          onChange={(e) => setReqDeliveryLng(e.target.value)}
                        />
                      </div>
                      {deliveryQuote && (
                        <div className="rounded-lg border border-[#D99A36]/40 bg-[#FFFBF2] p-3 text-xs text-[#172B40]">
                          <p className="font-semibold">
                            Estimated Delivery Quote (
                            {deliveryQuote.pricing_rule_code})
                          </p>
                          <p className="mt-1 text-[#34495E]">
                            Pickup: ₹
                            {(
                              deliveryQuote.pickup_delivery_fee_paise / 100
                            ).toFixed(0)}{" "}
                            • Return: ₹
                            {(
                              deliveryQuote.return_delivery_fee_paise / 100
                            ).toFixed(0)}{" "}
                            • Total: ₹
                            {(
                              deliveryQuote.total_delivery_fee_paise / 100
                            ).toFixed(0)}
                            {deliveryQuote.estimated_distance_km != null
                              ? ` (~${deliveryQuote.estimated_distance_km} km straight-line Haversine)`
                              : ""}
                          </p>
                        </div>
                      )}
                    </div>
                  )}

                  <Input
                    label="Message to Owner (Optional)"
                    value={reqMessage}
                    onChange={(e) => setReqMessage(e.target.value)}
                    placeholder="Pickup timing or project notes..."
                  />

                  <div className="rounded-lg border border-[#DCE1E5] bg-white p-3 text-xs">
                    <div className="flex justify-between text-[#5C6873]">
                      <span>
                        Estimated Rental ({estimatedDays} day
                        {estimatedDays === 1 ? "" : "s"})
                      </span>
                      <span className="font-semibold text-[#172B40]">
                        ₹{estimatedBaseTotal.toFixed(0)}
                      </span>
                    </div>
                    <div className="mt-1 flex justify-between text-[#5C6873]">
                      <span>Refundable Deposit Proposal</span>
                      <span className="font-semibold text-[#172B40]">
                        ₹{Number(reqDepositRupees || "0").toFixed(0)}
                      </span>
                    </div>
                    {deliveryQuote && (
                      <div className="mt-1 flex justify-between text-[#5C6873]">
                        <span>Estimated Delivery Legs</span>
                        <span className="font-semibold text-[#172B40]">
                          ₹
                          {(
                            deliveryQuote.total_delivery_fee_paise / 100
                          ).toFixed(0)}
                        </span>
                      </div>
                    )}
                  </div>

                  <Button
                    type="submit"
                    variant="accent"
                    size="lg"
                    className="w-full"
                    disabled={reqSubmitting}
                  >
                    {reqSubmitting
                      ? "Sending Request..."
                      : "Send Rental Request"}
                  </Button>
                </form>
              ) : (
                <Alert tone="info">
                  You own this listing and cannot initiate a rental negotiation
                  on your own item.
                </Alert>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
