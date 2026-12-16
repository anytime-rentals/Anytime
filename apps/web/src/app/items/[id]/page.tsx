"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  AnytimeLogo,
  AnytimeMap,
  AuthPanel,
  Badge,
  Button,
  CalendarIcon,
  CameraIcon,
  Card,
  CheckCircleIcon,
  Input,
  LocationSearchInput,
  MapPinIcon,
  Modal,
  PackageIcon,
  ShieldCheckIcon,
  Skeleton,
  StarIcon,
  TruckIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  DeliveryQuote,
  FulfillmentMode,
  ItemSummary,
  MapRuntimeConfig,
  RentalReview,
} from "@anytime/shared-types";
import { ListingCard } from "../../../components/ListingCard";

export default function ProductDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, client, logout } = useAuth();
  const itemId = params?.id;

  const [item, setItem] = useState<ItemSummary | null>(null);
  const [reviews, setReviews] = useState<RentalReview[]>([]);
  const [similarItems, setSimilarItems] = useState<ItemSummary[]>([]);
  const [mapConfig, setMapConfig] = useState<MapRuntimeConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activePhotoIdx, setActivePhotoIdx] = useState(0);
  const [imgFailed, setImgFailed] = useState(false);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);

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

  const loadItem = useCallback(async () => {
    if (!itemId) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, itemRevs, cfg] = await Promise.all([
        client.getItem(itemId),
        client.getItemReviews(itemId).catch(() => []),
        client.getMapConfig().catch(() => null),
      ]);
      setItem(detail);
      setReviews(itemRevs);
      setMapConfig(cfg);
      setReqDailyRupees(String(Math.round(detail.daily_rate_paise / 100)));
      setReqDepositRupees(
        String(Math.round(detail.security_deposit_paise / 100)),
      );
      setActivePhotoIdx(0);
      setImgFailed(false);

      const similarRes = await client
        .discoverItems({
          category_id: detail.category_id ?? undefined,
          category: detail.category_id ? undefined : detail.category,
          lat: detail.latitude,
          lng: detail.longitude,
          radius_km: 30,
          limit: 5,
        })
        .catch(() => ({ items: [], total: 0 }));
      setSimilarItems(
        similarRes.items.filter((cand) => cand.id !== detail.id).slice(0, 4),
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load product details.",
      );
    } finally {
      setLoading(false);
    }
  }, [client, itemId]);

  useEffect(() => {
    void loadItem();
  }, [loadItem]);

  useEffect(() => {
    if (!item) return;
    if (reqPickupMode === "SELF" && reqReturnMode === "SELF") {
      setDeliveryQuote(null);
      return;
    }
    const hasCoords =
      reqDeliveryLat.trim() !== "" && reqDeliveryLng.trim() !== "";
    void client
      .getDeliveryQuote({
        itemId: item.id,
        pickupMode: reqPickupMode,
        returnMode: reqReturnMode,
        deliveryLat: hasCoords ? Number(reqDeliveryLat) : undefined,
        deliveryLng: hasCoords ? Number(reqDeliveryLng) : undefined,
      })
      .then(setDeliveryQuote)
      .catch(() => setDeliveryQuote(null));
  }, [
    client,
    item,
    reqDeliveryLat,
    reqDeliveryLng,
    reqPickupMode,
    reqReturnMode,
  ]);

  async function handleRequestSubmit(e: FormEvent) {
    e.preventDefault();
    if (!item) return;
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    setReqSubmitting(true);
    setReqError(null);
    setReqNotice(null);
    try {
      const hasCoords =
        reqDeliveryLat.trim() !== "" && reqDeliveryLng.trim() !== "";
      await client.createRentalRequest({
        item_id: item.id,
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
      setReqNotice("Rental request sent! Redirecting to Negotiations...");
      router.push("/?tab=NEGOTIATIONS");
    } catch (err) {
      setReqError(
        err instanceof Error ? err.message : "Could not send rental request.",
      );
    } finally {
      setReqSubmitting(false);
    }
  }

  const images = (item?.media ?? []).filter((m) => m.media_type === "IMAGE");
  const activeImage = images[activePhotoIdx] ?? images[0];
  const resolvedCover =
    activeImage && !imgFailed
      ? client.resolveMediaUrl(activeImage.media_url)
      : null;

  const estimatedDays = (() => {
    if (!reqStartAt || !reqEndAt) return 1;
    const diff = new Date(reqEndAt).getTime() - new Date(reqStartAt).getTime();
    if (!Number.isFinite(diff) || diff <= 0) return 1;
    return Math.max(1, Math.ceil(diff / (1000 * 60 * 60 * 24)));
  })();

  const estimatedRentalRupees =
    Math.max(0, Number(reqDailyRupees || "0")) * estimatedDays;
  const attributeEntries = Object.entries(item?.attributes ?? {}).filter(
    ([, v]) => v !== null && v !== undefined && String(v).trim() !== "",
  );
  const avgScore =
    reviews.length > 0
      ? (
          reviews.reduce((sum, r) => sum + r.overall_rating, 0) /
          reviews.length
        ).toFixed(1)
      : null;

  return (
    <div className="min-h-screen overflow-x-clip bg-[#FFF9E8] text-[#242424]">
      <header className="sticky top-0 z-30 border-b border-[#EAEAEA] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-2 px-4 sm:gap-3 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-2 sm:gap-4">
            <Link href="/" className="shrink-0">
              <AnytimeLogo size="sm" />
            </Link>
            <Link
              href="/?tab=DISCOVERY"
              className="shrink-0 rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] px-2.5 py-1.5 text-xs font-semibold text-[#242424] hover:border-[#D99B00] sm:px-3"
            >
              ← <span className="hidden sm:inline">Back to </span>Discovery
            </Link>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {user ? (
              <>
                <Link
                  href="/?tab=RENTALS"
                  className="rounded-xl border border-[#EAEAEA] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#242424] hover:bg-[#FFF9E8] sm:px-3"
                >
                  Rentals
                </Link>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void logout(false)}
                >
                  Sign Out
                </Button>
              </>
            ) : (
              <Button
                variant="primary"
                size="sm"
                onClick={() => setAuthModalOpen(true)}
              >
                Sign In / Join
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1440px] space-y-8 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {loading ? (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <Skeleton className="aspect-[4/3] w-full rounded-2xl" />
              <Skeleton className="h-32 w-full rounded-2xl" />
            </div>
            <div className="lg:col-span-5">
              <Skeleton className="h-96 w-full rounded-2xl" />
            </div>
          </div>
        ) : error || !item ? (
          <Card title="Listing Unavailable">
            <Alert tone="error" className="mb-4">
              {error ?? "Rental item could not be found."}
            </Alert>
            <Link
              href="/?tab=DISCOVERY"
              className="inline-flex rounded-xl bg-[#F5C542] px-4 py-2 text-sm font-semibold text-[#242424]"
            >
              Return to Marketplace
            </Link>
          </Card>
        ) : (
          <>
            <div className="grid items-start gap-8 lg:grid-cols-12">
              {/* Left Column: Gallery, Details, Attributes, Map, Reviews */}
              <div className="min-w-0 space-y-6 lg:col-span-7">
                <nav
                  aria-label="Breadcrumb"
                  className="flex flex-wrap items-center gap-1.5 text-xs text-[#737373]"
                >
                  <Link href="/" className="font-medium hover:text-[#242424]">
                    Marketplace
                  </Link>
                  <span>/</span>
                  <Link
                    href="/?tab=DISCOVERY"
                    className="font-medium hover:text-[#242424]"
                  >
                    {item.category}
                  </Link>
                  {item.subcategory_name && (
                    <>
                      <span>/</span>
                      <span className="font-semibold text-[#242424]">
                        {item.subcategory_name}
                      </span>
                    </>
                  )}
                </nav>

                <div className="overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white p-3">
                  <div className="relative aspect-[16/10] w-full overflow-hidden rounded-xl bg-[#FFF9E8]">
                    {resolvedCover ? (
                      <button
                        type="button"
                        onClick={() => setLightboxOpen(true)}
                        className="group relative h-full w-full text-left focus:outline-none"
                        title="Expand image"
                      >
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={resolvedCover}
                          alt={item.title}
                          onError={() => setImgFailed(true)}
                          className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.02]"
                        />
                        <span className="absolute bottom-3 right-3 rounded-full bg-[#242424]/80 px-3 py-1 text-[11px] font-semibold text-white">
                          View photo {activePhotoIdx + 1} of {images.length}
                        </span>
                      </button>
                    ) : (
                      <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-[#737373]">
                        <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[#E9AD16]/40 bg-[#FFF1BD] text-[#737373]">
                          <CameraIcon size={22} />
                        </div>
                        <p className="text-xs font-medium">
                          No listing photos added by owner yet
                        </p>
                      </div>
                    )}
                  </div>

                  {images.length > 1 && (
                    <div className="mt-3 flex gap-2.5 overflow-x-auto pb-1">
                      {images.map((m, idx) => (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => {
                            setImgFailed(false);
                            setActivePhotoIdx(idx);
                          }}
                          className={`h-16 w-24 shrink-0 overflow-hidden rounded-xl border transition ${
                            idx === activePhotoIdx
                              ? "border-[#D99B00] ring-2 ring-[#F5C542]"
                              : "border-[#EAEAEA] opacity-80 hover:opacity-100"
                          }`}
                        >
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={client.resolveMediaUrl(m.media_url)}
                            alt={`${item.title} photo ${idx + 1}`}
                            className="h-full w-full object-cover"
                          />
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <Card>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="primary">{item.category}</Badge>
                    {item.subcategory_name && (
                      <Badge tone="accent">{item.subcategory_name}</Badge>
                    )}
                    <Badge tone={item.is_active ? "success" : "neutral"}>
                      {item.is_active ? "Available for Rent" : "Currently Paused"}
                    </Badge>
                  </div>

                  <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-[#242424] sm:text-3xl">
                    {item.title}
                  </h1>

                  <p className="mt-1.5 flex items-center gap-1.5 text-sm text-[#737373]">
                    <MapPinIcon size={15} className="text-[#D99B00]" />
                    <span>
                      {item.neighborhood
                        ? `${item.neighborhood}, ${item.city}`
                        : item.city}{" "}
                      • Listed by{" "}
                      <Link
                        href={`/users/${item.owner.id}`}
                        className="font-bold text-[#242424] underline decoration-[#F5C542] underline-offset-2 hover:text-[#946400]"
                      >
                        {item.owner.full_name}
                      </Link>
                    </span>
                  </p>

                  <p className="mt-4 text-sm leading-relaxed text-[#242424]">
                    {item.description}
                  </p>

                  {attributeEntries.length > 0 && (
                    <div className="mt-5 border-t border-[#EAEAEA] pt-4">
                      <h2 className="text-xs font-bold uppercase tracking-wider text-[#737373]">
                        Item Specifications & Attributes
                      </h2>
                      <dl className="mt-3 grid gap-2.5 sm:grid-cols-2">
                        {attributeEntries.map(([k, val]) => (
                          <div
                            key={k}
                            className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2.5"
                          >
                            <dt className="text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                              {k.replace(/_/g, " ")}
                            </dt>
                            <dd className="mt-0.5 text-sm font-bold text-[#242424]">
                              {String(val)}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    </div>
                  )}

                  <div className="mt-5 grid gap-3 border-t border-[#EAEAEA] pt-4 sm:grid-cols-2">
                    <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5">
                      <p className="flex items-center gap-1.5 text-xs font-bold text-[#242424]">
                        <ShieldCheckIcon size={15} className="text-[#D99B00]" />
                        Rental Condition & Rules
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-[#737373]">
                        {item.condition_summary}. Handovers use 6-digit In-App
                        Handover Codes and condition photo checkpoints.
                      </p>
                    </div>
                    <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5">
                      <p className="flex items-center gap-1.5 text-xs font-bold text-[#242424]">
                        <TruckIcon size={15} className="text-[#D99B00]" />
                        Pickup & Return Modes
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-[#737373]">
                        Self-pickup & self-return are always available.{" "}
                        {item.allows_delivery_pickup || item.allows_delivery_return
                          ? "Optional delivery partner transport is supported for eligible legs."
                          : "Owner prefers self-handover for this item."}
                      </p>
                    </div>
                  </div>
                </Card>

                <Card
                  title="Availability & Reserved Windows"
                  subtitle="Confirmed rentals and owner blackout dates"
                >
                  {item.availability_blocks.length === 0 ? (
                    <p className="flex items-center gap-2 text-sm text-[#166534]">
                      <CheckCircleIcon size={16} /> Currently open across upcoming
                      dates — propose your rental window to lock dates.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {item.availability_blocks.map((blk) => (
                        <div
                          key={blk.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2.5 text-xs"
                        >
                          <div className="flex items-center gap-2">
                            <CalendarIcon size={14} className="text-[#D99B00]" />
                            <Badge tone="neutral">{blk.reason}</Badge>
                          </div>
                          <span className="font-medium text-[#242424]">
                            {new Date(blk.starts_at).toLocaleString()} →{" "}
                            {new Date(blk.ends_at).toLocaleString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card
                  title="Approximate Pickup Location"
                  subtitle="Exact handover address stays private until both parties confirm the rental"
                >
                  <AnytimeMap
                    tileUrl={mapConfig?.map_tile_url}
                    attribution={mapConfig?.map_attribution}
                    center={{
                      latitude: item.latitude,
                      longitude: item.longitude,
                    }}
                    markers={[
                      {
                        id: item.id,
                        latitude: item.latitude,
                        longitude: item.longitude,
                        title: item.title,
                        subtitle: `${
                          item.neighborhood ?? item.city
                        } (Approximate public area)`,
                        badge: "APPROX AREA",
                        color: "#D99B00",
                      },
                    ]}
                    heightClassName="h-[260px]"
                  />
                </Card>

                <Card
                  title="Verified Post-Rental Reviews"
                  headerExtra={
                    avgScore ? (
                      <Badge tone="primary">
                        <StarIcon size={12} /> {avgScore} / 5 ({reviews.length})
                      </Badge>
                    ) : undefined
                  }
                >
                  {reviews.length === 0 ? (
                    <p className="text-sm text-[#737373]">
                      No verified rental reviews yet for this listing.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {reviews.map((rev) => (
                        <div
                          key={rev.id}
                          className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-[#242424]">
                              {rev.reviewer_name}
                            </span>
                            <span className="font-bold text-[#D99B00]">
                              {rev.overall_rating}/5 ★
                            </span>
                          </div>
                          <p className="mt-1 text-sm text-[#242424]">
                            {rev.comment}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              </div>

              {/* Right Column: Sticky Pricing & Request Rental Builder */}
              <div className="min-w-0 lg:sticky lg:top-24 lg:col-span-5">
                <Card>
                  <div className="flex items-baseline justify-between border-b border-[#EAEAEA] pb-4">
                    <div>
                      <p className="text-3xl font-extrabold text-[#242424]">
                        ₹{(item.daily_rate_paise / 100).toFixed(0)}
                        <span className="text-sm font-normal text-[#737373]">
                          {" "}
                          / day
                        </span>
                      </p>
                      <div className="mt-1 flex flex-wrap gap-3 text-xs text-[#737373]">
                        {item.hourly_rate_paise && (
                          <span>
                            ₹{(item.hourly_rate_paise / 100).toFixed(0)}/hr
                          </span>
                        )}
                        {item.weekly_rate_paise && (
                          <span>
                            ₹{(item.weekly_rate_paise / 100).toFixed(0)}/week
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#737373]">
                        Refundable Deposit
                      </p>
                      <p className="text-base font-bold text-[#242424]">
                        ₹{(item.security_deposit_paise / 100).toFixed(0)}
                      </p>
                    </div>
                  </div>

                  {user && user.id === item.owner_id ? (
                    <div className="mt-4 space-y-3">
                      <Alert tone="info">
                        You own this listing and cannot request a rental on your
                        own item.
                      </Alert>
                      <Link
                        href="/?tab=MY_LISTINGS"
                        className="inline-flex w-full items-center justify-center rounded-xl bg-[#F5C542] px-4 py-2.5 text-sm font-semibold text-[#242424] hover:bg-[#E9AD16]"
                      >
                        Manage in Owner Dashboard
                      </Link>
                    </div>
                  ) : (
                    <form
                      onSubmit={handleRequestSubmit}
                      className="mt-4 space-y-4"
                    >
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
                          <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                            Pickup Mode
                          </label>
                          <select
                            value={reqPickupMode}
                            onChange={(e) =>
                              setReqPickupMode(e.target.value as FulfillmentMode)
                            }
                            className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                          >
                            <option value="SELF">SELF (Free Handover)</option>
                            {item.allows_delivery_pickup && (
                              <option value="DELIVERY">
                                DELIVERY (Partner Courier)
                              </option>
                            )}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                            Return Mode
                          </label>
                          <select
                            value={reqReturnMode}
                            onChange={(e) =>
                              setReqReturnMode(e.target.value as FulfillmentMode)
                            }
                            className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                          >
                            <option value="SELF">SELF (Free Return)</option>
                            {item.allows_delivery_return && (
                              <option value="DELIVERY">
                                DELIVERY (Partner Return)
                              </option>
                            )}
                          </select>
                        </div>
                      </div>

                      {(reqPickupMode === "DELIVERY" ||
                        reqReturnMode === "DELIVERY") && (
                        <div className="space-y-3 rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5">
                          <LocationSearchInput
                            label="Search Delivery Address (OSM Nominatim)"
                            cityHint={item.city}
                            onSelectLocation={(match) => {
                              setReqDeliveryAddress(match.display_name);
                              setReqDeliveryLat(String(match.latitude));
                              setReqDeliveryLng(String(match.longitude));
                            }}
                          />
                          <Input
                            label="Delivery Address"
                            value={reqDeliveryAddress}
                            onChange={(e) =>
                              setReqDeliveryAddress(e.target.value)
                            }
                            placeholder="Street, apartment, landmark"
                            required
                          />
                          <AnytimeMap
                            tileUrl={mapConfig?.map_tile_url}
                            attribution={mapConfig?.map_attribution}
                            center={{
                              latitude:
                                Number(reqDeliveryLat) || item.latitude,
                              longitude:
                                Number(reqDeliveryLng) || item.longitude,
                            }}
                            selectedPin={
                              reqDeliveryLat && reqDeliveryLng
                                ? {
                                    latitude: Number(reqDeliveryLat),
                                    longitude: Number(reqDeliveryLng),
                                    label: reqDeliveryAddress || "Delivery Pin",
                                  }
                                : null
                            }
                            onSelectLocation={({ latitude, longitude }) => {
                              setReqDeliveryLat(String(latitude));
                              setReqDeliveryLng(String(longitude));
                            }}
                            heightClassName="h-[190px]"
                          />
                          {deliveryQuote && (
                            <div className="rounded-xl border border-[#E9AD16]/60 bg-[#FFF1BD] p-3 text-xs text-[#242424]">
                              <p className="font-bold">
                                Estimated Delivery Quote (
                                {deliveryQuote.pricing_rule_code})
                              </p>
                              <p className="mt-1">
                                Pickup ₹
                                {(
                                  deliveryQuote.pickup_delivery_fee_paise / 100
                                ).toFixed(0)}{" "}
                                • Return ₹
                                {(
                                  deliveryQuote.return_delivery_fee_paise / 100
                                ).toFixed(0)}{" "}
                                • Total Delivery ₹
                                {(
                                  deliveryQuote.total_delivery_fee_paise / 100
                                ).toFixed(0)}
                                {deliveryQuote.estimated_distance_km != null
                                  ? ` (~${deliveryQuote.estimated_distance_km} km Haversine)`
                                  : ""}
                              </p>
                            </div>
                          )}
                        </div>
                      )}

                      <Input
                        label="Note to Owner (Optional)"
                        value={reqMessage}
                        onChange={(e) => setReqMessage(e.target.value)}
                        placeholder="Preferred pickup time or project context..."
                      />

                      <div className="space-y-1.5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs">
                        <div className="flex justify-between text-[#737373]">
                          <span>
                            Rental ({estimatedDays} day
                            {estimatedDays === 1 ? "" : "s"})
                          </span>
                          <span className="font-bold text-[#242424]">
                            ₹{estimatedRentalRupees.toFixed(0)}
                          </span>
                        </div>
                        <div className="flex justify-between text-[#737373]">
                          <span>Refundable Deposit</span>
                          <span className="font-bold text-[#242424]">
                            ₹{Number(reqDepositRupees || "0").toFixed(0)}
                          </span>
                        </div>
                        {deliveryQuote && (
                          <div className="flex justify-between text-[#737373]">
                            <span>Estimated Delivery</span>
                            <span className="font-bold text-[#242424]">
                              ₹
                              {(
                                deliveryQuote.total_delivery_fee_paise / 100
                              ).toFixed(0)}
                            </span>
                          </div>
                        )}
                      </div>

                      {user ? (
                        <Button
                          type="submit"
                          variant="primary"
                          size="lg"
                          className="w-full"
                          disabled={reqSubmitting}
                        >
                          {reqSubmitting
                            ? "Sending Request..."
                            : "Request Rental"}
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          variant="primary"
                          size="lg"
                          className="w-full"
                          onClick={() => setAuthModalOpen(true)}
                        >
                          Sign In to Request Rental
                        </Button>
                      )}
                    </form>
                  )}
                </Card>
              </div>
            </div>

            {similarItems.length > 0 && (
              <section className="space-y-4 border-t border-[#EAEAEA] pt-8">
                <div className="flex items-center gap-2">
                  <PackageIcon size={18} className="text-[#D99B00]" />
                  <h2 className="text-xl font-extrabold text-[#242424]">
                    Similar Nearby Rentals
                  </h2>
                </div>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {similarItems.map((sim) => (
                    <ListingCard key={sim.id} item={sim} />
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </main>

      <Modal
        open={lightboxOpen && Boolean(resolvedCover)}
        onClose={() => setLightboxOpen(false)}
        title={item?.title ?? "Product Photo"}
        maxWidth="2xl"
      >
        {resolvedCover && (
          <div className="space-y-3">
            <div className="overflow-hidden rounded-xl border border-[#EAEAEA] bg-[#FFF9E8]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={resolvedCover}
                alt={item?.title ?? "Product photo"}
                className="max-h-[70vh] w-full object-contain"
              />
            </div>
            {images.length > 1 && (
              <div className="flex justify-center gap-2">
                {images.map((m, idx) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setActivePhotoIdx(idx)}
                    className={`h-12 w-16 overflow-hidden rounded-lg border ${
                      idx === activePhotoIdx
                        ? "border-[#D99B00] ring-2 ring-[#F5C542]"
                        : "border-[#EAEAEA] opacity-70"
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={client.resolveMediaUrl(m.media_url)}
                      alt={`Thumbnail ${idx + 1}`}
                      className="h-full w-full object-cover"
                    />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        title="Sign in or Join Anytime"
        subtitle="Authenticate to send rental requests, chat with owners, and unlock Rental Passes"
        maxWidth="md"
      >
        <AuthPanel
          appName="Anytime"
          allowRegistration={true}
          onSuccess={() => setAuthModalOpen(false)}
        />
      </Modal>
    </div>
  );
}
