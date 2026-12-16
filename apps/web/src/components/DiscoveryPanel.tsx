"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  AnytimeMap,
  Badge,
  Button,
  CameraIcon,
  Card,
  CardSkeletonGrid,
  CategoryIcon,
  EmptyState,
  Input,
  ListIcon,
  MapIcon,
  MapPinIcon,
  PackageIcon,
  SearchIcon,
  SlidersIcon,
  TruckIcon,
  XIcon,
  useAuth,
  type AnytimeMapMarker,
} from "@anytime/design-system";
import type {
  CategoryNode,
  ItemSummary,
  MapRuntimeConfig,
} from "@anytime/shared-types";
import {
  loadDiscoveryViewMode,
  saveDiscoveryViewMode,
  type DiscoveryViewMode,
  type PreferredLocation,
} from "../lib/locationPreference";
import { ListingCard } from "./ListingCard";

export interface DiscoveryPanelProps {
  categories: CategoryNode[];
  preferredLocation: PreferredLocation | null;
  onOpenLocationPicker: () => void;
  initialQuery?: string;
  initialCategoryId?: string;
  initialSubcategoryId?: string;
}

export function DiscoveryPanel({
  categories,
  preferredLocation,
  onOpenLocationPicker,
  initialQuery = "",
  initialCategoryId = "",
  initialSubcategoryId = "",
}: DiscoveryPanelProps) {
  const { client } = useAuth();
  const [items, setItems] = useState<ItemSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedMapItem, setSelectedMapItem] = useState<ItemSummary | null>(
    null,
  );

  const [queryText, setQueryText] = useState(initialQuery);
  const [city, setCity] = useState("");
  const [categoryId, setCategoryId] = useState(initialCategoryId);
  const [subcategoryId, setSubcategoryId] = useState(initialSubcategoryId);
  const [minDailyRupees, setMinDailyRupees] = useState("");
  const [maxDailyRupees, setMaxDailyRupees] = useState("");
  const [deliveryPickupOnly, setDeliveryPickupOnly] = useState(false);
  const [deliveryReturnOnly, setDeliveryReturnOnly] = useState(false);
  const [radiusKm, setRadiusKm] = useState("25");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [sortBy, setSortBy] = useState<
    "newest" | "price_asc" | "price_desc" | "distance"
  >(preferredLocation ? "distance" : "newest");
  const [showFilters, setShowFilters] = useState(false);
  const [viewMode, setViewMode] = useState<DiscoveryViewMode>("SPLIT");
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);

  useEffect(() => {
    setViewMode(loadDiscoveryViewMode());
  }, []);

  useEffect(() => {
    setQueryText(initialQuery);
  }, [initialQuery]);

  useEffect(() => {
    setCategoryId(initialCategoryId);
    setSubcategoryId(initialSubcategoryId);
  }, [initialCategoryId, initialSubcategoryId]);

  useEffect(() => {
    if (preferredLocation && sortBy === "newest") {
      setSortBy("distance");
    }
  }, [preferredLocation, sortBy]);

  useEffect(() => {
    void client
      .getMapConfig()
      .then(setMapConfig)
      .catch(() => null);
  }, [client]);

  function handleViewModeChange(next: DiscoveryViewMode) {
    setViewMode(next);
    saveDiscoveryViewMode(next);
  }

  const activeCategory = categories.find((c) => c.id === categoryId) ?? null;

  const runSearch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const parsedMin = minDailyRupees.trim()
        ? Math.round(Number(minDailyRupees) * 100)
        : undefined;
      const parsedMax = maxDailyRupees.trim()
        ? Math.round(Number(maxDailyRupees) * 100)
        : undefined;

      const hasCoords = preferredLocation !== null;
      const effectiveSort =
        sortBy === "distance" && !hasCoords ? "newest" : sortBy;

      const res = await client.discoverItems({
        q: queryText || undefined,
        city: city || undefined,
        category_id: categoryId || undefined,
        subcategory_id: subcategoryId || undefined,
        min_daily_rate_paise:
          parsedMin !== undefined && !Number.isNaN(parsedMin)
            ? parsedMin
            : undefined,
        max_daily_rate_paise:
          parsedMax !== undefined && !Number.isNaN(parsedMax)
            ? parsedMax
            : undefined,
        delivery_pickup_only: deliveryPickupOnly || undefined,
        delivery_return_only: deliveryReturnOnly || undefined,
        lat: hasCoords ? preferredLocation.latitude : undefined,
        lng: hasCoords ? preferredLocation.longitude : undefined,
        radius_km: hasCoords && radiusKm ? Number(radiusKm) : undefined,
        start_at: startAt ? new Date(startAt).toISOString() : undefined,
        end_at: endAt ? new Date(endAt).toISOString() : undefined,
        sort: effectiveSort,
        limit: 60,
      });
      setItems(res.items);
      setTotal(res.total);
      setSelectedMapItem((prev) =>
        prev ? res.items.find((i) => i.id === prev.id) ?? null : null,
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load rentals.",
      );
    } finally {
      setLoading(false);
    }
  }, [
    categoryId,
    city,
    client,
    deliveryPickupOnly,
    deliveryReturnOnly,
    endAt,
    maxDailyRupees,
    minDailyRupees,
    preferredLocation,
    queryText,
    radiusKm,
    sortBy,
    startAt,
    subcategoryId,
  ]);

  useEffect(() => {
    void runSearch();
  }, [runSearch]);

  function handleClearFilters() {
    setQueryText("");
    setCity("");
    setCategoryId("");
    setSubcategoryId("");
    setMinDailyRupees("");
    setMaxDailyRupees("");
    setDeliveryPickupOnly(false);
    setDeliveryReturnOnly(false);
    setStartAt("");
    setEndAt("");
    setSortBy(preferredLocation ? "distance" : "newest");
  }

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    void runSearch();
  }

  const hasAppliedFilters = Boolean(
    queryText ||
      city ||
      categoryId ||
      subcategoryId ||
      minDailyRupees ||
      maxDailyRupees ||
      deliveryPickupOnly ||
      deliveryReturnOnly ||
      startAt ||
      endAt,
  );

  const discoveryMarkers: AnytimeMapMarker[] = items.map((item) => ({
    id: item.id,
    latitude: item.latitude,
    longitude: item.longitude,
    title: `${item.title} — ₹${(item.daily_rate_paise / 100).toFixed(0)}/day`,
    subtitle: `${item.subcategory_name ?? item.category} • ${
      item.neighborhood ?? item.city
    } (Approx. area)`,
    badge: item.is_approximate_location ? "APPROX AREA" : "LISTING",
    color: selectedMapItem?.id === item.id ? "#D99B00" : "#242424",
    onSelect: (markerId) => {
      const found = items.find((i) => i.id === markerId);
      if (found) setSelectedMapItem(found);
    },
  }));

  const selectedCoverUrl = (() => {
    if (!selectedMapItem) return null;
    const first = (selectedMapItem.media ?? []).find(
      (m) => m.media_type === "IMAGE",
    );
    return first ? client.resolveMediaUrl(first.media_url) : null;
  })();

  return (
    <div className="space-y-5">
      {/* Location Context Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E9AD16]/50 bg-[#FFF1BD]/55 px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F5C542] text-[#242424]">
            <MapPinIcon size={15} />
          </div>
          {preferredLocation ? (
            <div>
              <p className="font-bold text-[#242424]">
                Showing rentals around: {preferredLocation.label}
              </p>
              <p className="text-[#737373]">
                {preferredLocation.source === "manual"
                  ? "Manual location active"
                  : "Browser GPS active"}{" "}
                • {radiusKm} km radius • Exact owner addresses hidden on public map
              </p>
            </div>
          ) : (
            <div>
              <p className="font-bold text-[#242424]">
                Choose your location for nearby rentals
              </p>
              <p className="text-[#737373]">
                No city is assumed automatically. Select a neighborhood or allow
                browser GPS to sort by distance.
              </p>
            </div>
          )}
        </div>
        <Button variant="primary" size="sm" onClick={onOpenLocationPicker}>
          {preferredLocation ? "Change Location" : "Select / Search Location"}
        </Button>
      </div>

      {/* Search & Filter Command Bar */}
      <section className="relative z-10 space-y-3.5 rounded-2xl border border-[#EAEAEA] bg-white p-4 shadow-xs">
        <form onSubmit={handleSearchSubmit} className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-5">
            <Input
              label="Search Gear & Equipment"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              placeholder="Camera, PS5, drill, bike, tent, mic..."
            />
          </div>
          <div className="md:col-span-3">
            <Input
              label="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Filter by city name..."
            />
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
              Sort Order
            </label>
            <select
              value={sortBy}
              onChange={(e) =>
                setSortBy(
                  e.target.value as
                    | "newest"
                    | "price_asc"
                    | "price_desc"
                    | "distance",
                )
              }
              className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424] focus:border-[#D99B00] focus:outline-none"
            >
              <option value="newest">Newest</option>
              {preferredLocation && <option value="distance">Nearest</option>}
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
            </select>
          </div>
          <div className="flex items-end md:col-span-2">
            <Button type="submit" variant="primary" className="w-full">
              <SearchIcon size={15} /> Search
            </Button>
          </div>
        </form>

        {/* Responsive Category Selector: clean dropdowns on < sm mobile to avoid clipped pills, scrollable chips on sm+ */}
        <div className="grid gap-2 sm:hidden">
          <select
            aria-label="Filter by Category"
            value={categoryId}
            onChange={(e) => {
              setCategoryId(e.target.value);
              setSubcategoryId("");
            }}
            className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2 text-sm font-semibold text-[#242424]"
          >
            <option value="">All {categories.length} Categories</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>

          {activeCategory && activeCategory.subcategories.length > 0 && (
            <select
              aria-label="Filter by Subcategory"
              value={subcategoryId}
              onChange={(e) => setSubcategoryId(e.target.value)}
              className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
            >
              <option value="">All {activeCategory.name}</option>
              {activeCategory.subcategories.map((sub) => (
                <option key={sub.id} value={sub.id}>
                  {sub.name}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="hidden space-y-2 sm:block">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                setCategoryId("");
                setSubcategoryId("");
              }}
              className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                categoryId === ""
                  ? "border-[#E9AD16] bg-[#F5C542] text-[#242424]"
                  : "border-[#EAEAEA] bg-[#FFF9E8] text-[#242424] hover:border-[#D99B00]"
              }`}
            >
              All Categories
            </button>
            {categories.map((cat) => {
              const active = categoryId === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => {
                    setCategoryId(cat.id);
                    setSubcategoryId("");
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition ${
                    active
                      ? "border-[#E9AD16] bg-[#F5C542] text-[#242424]"
                      : "border-[#EAEAEA] bg-white text-[#242424] hover:border-[#D99B00] hover:bg-[#FFF9E8]"
                  }`}
                >
                  <CategoryIcon name={cat.icon_name} size={12} />
                  <span>{cat.name}</span>
                </button>
              );
            })}
          </div>

          {activeCategory && activeCategory.subcategories.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-[#FFF9E8] p-2">
              <span className="pl-1 text-[11px] font-bold uppercase tracking-wider text-[#737373]">
                {activeCategory.name}:
              </span>
              <button
                type="button"
                onClick={() => setSubcategoryId("")}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                  subcategoryId === ""
                    ? "bg-[#242424] text-white"
                    : "bg-white text-[#242424] hover:bg-[#FFF1BD]"
                }`}
              >
                All
              </button>
              {activeCategory.subcategories.map((sub) => (
                <button
                  key={sub.id}
                  type="button"
                  onClick={() => setSubcategoryId(sub.id)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    subcategoryId === sub.id
                      ? "bg-[#242424] text-white"
                      : "bg-white text-[#242424] hover:bg-[#FFF1BD]"
                  }`}
                >
                  {sub.name}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Filter Drawer Controls + Split/List/Map Toggle */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#EAEAEA] pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={showFilters ? "accent" : "outline"}
              size="sm"
              onClick={() => setShowFilters((prev) => !prev)}
            >
              <SlidersIcon size={14} />
              {showFilters ? "Hide Filters" : "Price, Dates & Radius"}
            </Button>
            <Button
              variant={deliveryPickupOnly ? "accent" : "outline"}
              size="sm"
              onClick={() => setDeliveryPickupOnly((prev) => !prev)}
            >
              <TruckIcon size={14} /> Delivery Available
            </Button>
            {hasAppliedFilters && (
              <Button variant="ghost" size="sm" onClick={handleClearFilters}>
                <XIcon size={13} /> Clear Filters
              </Button>
            )}
          </div>

          <div
            role="group"
            aria-label="Map and List View Toggle"
            className="inline-flex rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-1"
          >
            <button
              type="button"
              onClick={() => handleViewModeChange("SPLIT")}
              className={`inline-flex items-center gap-1 rounded-lg px-3 py-1 text-xs font-semibold transition ${
                viewMode === "SPLIT"
                  ? "bg-[#F5C542] text-[#242424] shadow-xs"
                  : "text-[#737373] hover:text-[#242424]"
              }`}
            >
              Split
            </button>
            <button
              type="button"
              onClick={() => handleViewModeChange("LIST")}
              className={`inline-flex items-center gap-1 rounded-lg px-3 py-1 text-xs font-semibold transition ${
                viewMode === "LIST"
                  ? "bg-[#F5C542] text-[#242424] shadow-xs"
                  : "text-[#737373] hover:text-[#242424]"
              }`}
            >
              <ListIcon size={13} /> List
            </button>
            <button
              type="button"
              onClick={() => handleViewModeChange("MAP")}
              className={`inline-flex items-center gap-1 rounded-lg px-3 py-1 text-xs font-semibold transition ${
                viewMode === "MAP"
                  ? "bg-[#F5C542] text-[#242424] shadow-xs"
                  : "text-[#737373] hover:text-[#242424]"
              }`}
            >
              <MapIcon size={13} /> Map
            </button>
          </div>
        </div>

        {showFilters && (
          <div className="grid gap-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 sm:grid-cols-2 lg:grid-cols-5">
            <Input
              label="Min Daily (₹)"
              type="number"
              min="0"
              value={minDailyRupees}
              onChange={(e) => setMinDailyRupees(e.target.value)}
              placeholder="0"
            />
            <Input
              label="Max Daily (₹)"
              type="number"
              min="0"
              value={maxDailyRupees}
              onChange={(e) => setMaxDailyRupees(e.target.value)}
              placeholder="Any"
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
            <Input
              label="Radius (km)"
              type="number"
              min="1"
              max="500"
              value={radiusKm}
              onChange={(e) => setRadiusKm(e.target.value)}
              disabled={!preferredLocation}
              hint={!preferredLocation ? "Set a location first" : undefined}
            />
            <div className="flex flex-wrap gap-4 text-xs font-medium text-[#242424] sm:col-span-2 lg:col-span-5">
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={deliveryPickupOnly}
                  onChange={(e) => setDeliveryPickupOnly(e.target.checked)}
                />
                Offers Delivery Pickup
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={deliveryReturnOnly}
                  onChange={(e) => setDeliveryReturnOnly(e.target.checked)}
                />
                Offers Delivery Return
              </label>
            </div>
          </div>
        )}
      </section>

      {error && <Alert tone="error">{error}</Alert>}

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#737373]">
        <p className="font-semibold text-[#242424]">
          {loading
            ? "Searching marketplace..."
            : `${items.length} of ${total} active rental listing${total === 1 ? "" : "s"}`}
        </p>
        <p>
          Public markers display approximate ~400m neighborhoods to protect owner
          privacy.
        </p>
      </div>

      {loading ? (
        <CardSkeletonGrid count={6} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<PackageIcon size={22} />}
          title="No Matching Rentals Found"
          description="Try widening your radius, clearing filters, or switching categories."
          action={
            <Button variant="primary" onClick={handleClearFilters}>
              Clear Applied Filters
            </Button>
          }
        />
      ) : (
        <div
          className={
            viewMode === "SPLIT"
              ? "relative z-0 grid items-start gap-6 lg:grid-cols-12"
              : "relative z-0 space-y-4"
          }
        >
          {viewMode !== "MAP" && (
            <div
              className={
                viewMode === "SPLIT"
                  ? "grid min-w-0 gap-4 sm:grid-cols-2 lg:col-span-7 xl:grid-cols-3"
                  : "grid min-w-0 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5"
              }
            >
              {items.map((item) => (
                <ListingCard
                  key={item.id}
                  item={item}
                  highlighted={selectedMapItem?.id === item.id}
                  onFocusMap={(it) => setSelectedMapItem(it)}
                />
              ))}
            </div>
          )}

          {viewMode !== "LIST" && (
            <div
              className={
                viewMode === "SPLIT"
                  ? "min-w-0 space-y-3 lg:sticky lg:top-24 lg:col-span-5"
                  : "min-w-0 space-y-3"
              }
            >
              <Card
                title="Interactive Map Discovery"
                subtitle="Select any marker pin to preview rate, photo, and open item"
              >
                <AnytimeMap
                  key={`discovery-map-${viewMode}`}
                  tileUrl={mapConfig?.map_tile_url}
                  attribution={mapConfig?.map_attribution}
                  center={
                    selectedMapItem
                      ? {
                          latitude: selectedMapItem.latitude,
                          longitude: selectedMapItem.longitude,
                        }
                      : preferredLocation
                        ? {
                            latitude: preferredLocation.latitude,
                            longitude: preferredLocation.longitude,
                          }
                        : undefined
                  }
                  markers={discoveryMarkers}
                  userLocation={
                    preferredLocation
                      ? {
                          latitude: preferredLocation.latitude,
                          longitude: preferredLocation.longitude,
                          label: preferredLocation.label,
                        }
                      : null
                  }
                  heightClassName={
                    viewMode === "MAP"
                      ? "h-[460px] sm:h-[580px]"
                      : "h-[360px] lg:h-[520px]"
                  }
                />
              </Card>

              {selectedMapItem && (
                <div className="flex items-center gap-3.5 rounded-2xl border border-[#D99B00] bg-white p-3.5 shadow-card">
                  <div className="h-20 w-24 shrink-0 overflow-hidden rounded-xl bg-[#FFF9E8]">
                    {selectedCoverUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={selectedCoverUrl}
                        alt={selectedMapItem.title}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-[#737373]">
                        <CameraIcon size={20} />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <Badge tone="accent">
                        {selectedMapItem.subcategory_name ??
                          selectedMapItem.category}
                      </Badge>
                    </div>
                    <h3 className="mt-1 truncate text-sm font-bold text-[#242424]">
                      {selectedMapItem.title}
                    </h3>
                    <p className="text-xs text-[#737373]">
                      {selectedMapItem.neighborhood ?? selectedMapItem.city} •{" "}
                      <strong className="text-[#242424]">
                        ₹{(selectedMapItem.daily_rate_paise / 100).toFixed(0)}/day
                      </strong>
                    </p>
                  </div>
                  <Link
                    href={`/items/${selectedMapItem.id}`}
                    className="inline-flex shrink-0 items-center rounded-xl bg-[#F5C542] px-3.5 py-2 text-xs font-bold text-[#242424] hover:bg-[#E9AD16]"
                  >
                    Open Item
                  </Link>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
