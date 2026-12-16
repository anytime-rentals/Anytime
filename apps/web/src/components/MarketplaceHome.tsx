"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import {
  ArrowRightIcon,
  Badge,
  Button,
  CalendarIcon,
  CardSkeletonGrid,
  CategoryIcon,
  CheckCircleIcon,
  EmptyState,
  MapPinIcon,
  Modal,
  PackageIcon,
  SearchIcon,
  ShieldCheckIcon,
  TruckIcon,
} from "@anytime/design-system";
import type { CategoryNode, ItemSummary } from "@anytime/shared-types";
import type { PreferredLocation } from "../lib/locationPreference";
import { ListingCard } from "./ListingCard";

export interface MarketplaceHomeProps {
  categories: CategoryNode[];
  popularItems: ItemSummary[];
  recentItems: ItemSummary[];
  loading: boolean;
  preferredLocation: PreferredLocation | null;
  onOpenLocationPicker: () => void;
  onSearchSubmit: (params: {
    q?: string;
    categoryId?: string;
    subcategoryId?: string;
  }) => void;
  onListYourItem: () => void;
}

const FOOTER_SECTIONS: Record<string, { title: string; body: string }> = {
  about: {
    title: "About Anytime",
    body: "Anytime is a rental-only peer-to-peer marketplace. Owners monetize unused gear safely while neighbors rent exactly what they need without buying.",
  },
  support: {
    title: "Help & Support",
    body: "Every confirmed rental issues a unique Rental ID, Digital Rental Pass, and In-App Handover Codes. Report issues directly from your active rental workspace.",
  },
  guidelines: {
    title: "Rental Guidelines",
    body: "Self-pickup and self-return are always available. Submit clear PRE_HANDOVER and POST_RETURN condition photos to protect both owners and renters.",
  },
  privacy: {
    title: "Terms & Privacy",
    body: "Exact pickup addresses and contact details remain hidden from public discovery and unlock strictly after a rental is confirmed.",
  },
  contact: {
    title: "Contact Anytime",
    body: "Need assistance with an active rental, delivery leg, or dispute? Open a case ticket in your Rentals workspace for Admin review.",
  },
};

export function MarketplaceHome({
  categories,
  popularItems,
  recentItems,
  loading,
  preferredLocation,
  onOpenLocationPicker,
  onSearchSubmit,
  onListYourItem,
}: MarketplaceHomeProps) {
  const [heroQuery, setHeroQuery] = useState("");
  const [heroCategoryId, setHeroCategoryId] = useState("");
  const [allCategoriesOpen, setAllCategoriesOpen] = useState(false);
  const [directorySearch, setDirectorySearch] = useState("");
  const [footerDialogKey, setFooterDialogKey] = useState<string | null>(null);

  // Separate photographed categories for clean hero tiles vs compact pills for icon-only categories.
  const photoCategories = categories.filter((c) => Boolean(c.image_url));
  const compactCategories = categories.filter((c) => !c.image_url);

  const combinedCatalog = Array.from(
    new Map(
      [...popularItems, ...recentItems].map((item) => [item.id, item]),
    ).values(),
  );

  // Avoid orphan 1-card rows on homepage shelves: show category shelves with >= 2 listings.
  const categoryShelves = categories
    .map((cat) => ({
      category: cat,
      items: combinedCatalog.filter(
        (item) =>
          item.category_id === cat.id ||
          item.category.toLowerCase() === cat.name.toLowerCase(),
      ),
    }))
    .filter((entry) => entry.items.length >= 2)
    .slice(0, 4);

  const popularSlice = popularItems.slice(0, 8);
  const popularIds = new Set(popularSlice.map((i) => i.id));
  const distinctRecent = recentItems.filter((i) => !popularIds.has(i.id));
  const recentDisplay = (
    distinctRecent.length >= 4 ? distinctRecent : recentItems
  ).slice(0, 4);

  const filteredDirectory = categories.filter((cat) => {
    const q = directorySearch.trim().toLowerCase();
    if (!q) return true;
    return (
      cat.name.toLowerCase().includes(q) ||
      cat.subcategories.some((s) => s.name.toLowerCase().includes(q))
    );
  });

  function handleHeroSearch(e: FormEvent) {
    e.preventDefault();
    onSearchSubmit({
      q: heroQuery.trim() || undefined,
      categoryId: heroCategoryId || undefined,
    });
  }

  const activeFooterInfo = footerDialogKey
    ? FOOTER_SECTIONS[footerDialogKey]
    : null;

  return (
    <div className="space-y-12 pb-6">
      {/* 1. Editorial Hero Section */}
      <section className="overflow-hidden rounded-3xl border border-[#EAEAEA] bg-white shadow-card">
        <div className="grid items-stretch lg:grid-cols-12">
          <div className="flex flex-col justify-center space-y-5 p-6 sm:p-9 lg:col-span-7 lg:p-11">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E9AD16]/60 bg-[#FFF1BD] px-3 py-1 text-xs font-semibold text-[#242424]">
                <ShieldCheckIcon size={14} className="text-[#D99B00]" />
                Rental-Only Marketplace
              </span>
              <span className="rounded-full border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-1 text-xs font-medium text-[#737373]">
                Self-pickup always free • Optional delivery
              </span>
            </div>

            <div className="space-y-3">
              <h1 className="text-3xl font-extrabold tracking-tight text-[#242424] sm:text-5xl lg:leading-[1.08]">
                Rent what you need.
              </h1>
              <p className="max-w-xl text-sm leading-relaxed text-[#737373] sm:text-base">
                Cameras, consoles, audio rigs, tools, outdoor gear, and home
                appliances from verified neighbors nearby — clear daily rates,
                Digital Rental Passes, and In-App Handover verification.
              </p>
            </div>

            <form
              onSubmit={handleHeroSearch}
              className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-2.5"
            >
              <div className="grid gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-5">
                  <SearchIcon
                    size={16}
                    className="pointer-events-none absolute left-3.5 top-3 text-[#737373]"
                  />
                  <input
                    value={heroQuery}
                    onChange={(e) => setHeroQuery(e.target.value)}
                    placeholder="Search cameras, PS5, drills..."
                    aria-label="Search rentals"
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white py-2.5 pl-10 pr-3 text-sm text-[#242424] placeholder:text-[#737373] focus:border-[#D99B00] focus:outline-none"
                  />
                </div>

                <div className="sm:col-span-4">
                  <select
                    value={heroCategoryId}
                    onChange={(e) => setHeroCategoryId(e.target.value)}
                    aria-label="Choose category"
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2.5 text-sm text-[#242424] focus:border-[#D99B00] focus:outline-none"
                  >
                    <option value="">All {categories.length} Categories</option>
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="sm:col-span-3">
                  <Button type="submit" variant="primary" className="h-full w-full">
                    Search Gear
                  </Button>
                </div>
              </div>

              <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 px-1 text-xs">
                <button
                  type="button"
                  onClick={onOpenLocationPicker}
                  className="inline-flex items-center gap-1.5 font-semibold text-[#242424] transition hover:text-[#D99B00]"
                >
                  <MapPinIcon size={14} className="shrink-0 text-[#D99B00]" />
                  <span>
                    {preferredLocation
                      ? `Near: ${preferredLocation.city ?? preferredLocation.label}`
                      : "Set location for nearby rentals"}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => onSearchSubmit({})}
                  className="inline-flex items-center gap-1 font-semibold text-[#242424] hover:text-[#D99B00]"
                >
                  Open Interactive Map <ArrowRightIcon size={13} />
                </button>
              </div>
            </form>
          </div>

          <div className="relative min-h-[240px] bg-[#FFF9E8] sm:min-h-[300px] lg:col-span-5 lg:min-h-[420px]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/images/hero-marketplace.jpg"
              alt="Cameras, wireless headphones, helmet, and power drill ready to rent on Anytime"
              className="h-full w-full object-cover"
            />
          </div>
        </div>
      </section>

      {/* 2. Shop by Category (Photographed Grid + Subcategory Directory) */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-xl font-extrabold tracking-tight text-[#242424] sm:text-2xl">
              Shop by Category
            </h2>
            <p className="mt-0.5 text-sm text-[#737373]">
              Browse verified rentals across {categories.length} structured
              marketplace categories.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setAllCategoriesOpen(true)}
          >
            View All {categories.length} Categories
          </Button>
        </div>

        <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {photoCategories.slice(0, 6).map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => onSearchSubmit({ categoryId: cat.id })}
              className="group flex flex-col overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white text-left shadow-xs transition duration-200 hover:-translate-y-0.5 hover:border-[#D99B00] hover:shadow-card"
            >
              <div className="relative aspect-[4/3] w-full overflow-hidden bg-[#FFF9E8]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={cat.image_url!}
                  alt={cat.name}
                  className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.04]"
                />
              </div>
              <div className="p-3">
                <p className="truncate text-sm font-bold text-[#242424] group-hover:text-[#D99B00]">
                  {cat.name}
                </p>
                <p className="mt-0.5 text-[11px] text-[#737373]">
                  {cat.subcategories.length} subcategories
                  {cat.item_count > 0 ? ` • ${cat.item_count}` : ""}
                </p>
              </div>
            </button>
          ))}
        </div>

        {photoCategories.length > 6 && (
          <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 md:grid-cols-5">
            {photoCategories.slice(6).map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => onSearchSubmit({ categoryId: cat.id })}
                className="group flex items-center gap-3 overflow-hidden rounded-xl border border-[#EAEAEA] bg-white p-2 text-left transition hover:border-[#D99B00] hover:bg-[#FFF9E8]/40"
              >
                <div className="h-14 w-16 shrink-0 overflow-hidden rounded-lg bg-[#FFF9E8]">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={cat.image_url!}
                    alt={cat.name}
                    className="h-full w-full object-cover transition group-hover:scale-105"
                  />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-xs font-bold text-[#242424] group-hover:text-[#D99B00]">
                    {cat.name}
                  </p>
                  <p className="text-[11px] text-[#737373]">
                    {cat.subcategories.length} types
                    {cat.item_count > 0 ? ` • ${cat.item_count}` : ""}
                  </p>
                </div>
              </button>
            ))}
          </div>
        )}

        {compactCategories.length > 0 && (
          <div className="no-scrollbar flex items-center gap-2 overflow-x-auto pt-1">
            <span className="shrink-0 text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
              More Categories:
            </span>
            {compactCategories.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => onSearchSubmit({ categoryId: cat.id })}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-medium text-[#242424] transition hover:border-[#D99B00] hover:bg-[#FFF1BD]/50"
              >
                <CategoryIcon name={cat.icon_name} size={13} className="text-[#D99B00]" />
                <span>{cat.name}</span>
                {cat.item_count > 0 && (
                  <span className="rounded-full bg-[#FFF9E8] px-1.5 text-[10px] font-bold text-[#737373]">
                    {cat.item_count}
                  </span>
                )}
              </button>
            ))}
          </div>
        )}
      </section>

      {/* 3. Popular Rentals Near You */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-xl font-extrabold tracking-tight text-[#242424] sm:text-2xl">
              {preferredLocation
                ? `Popular Rentals Near ${preferredLocation.city ?? "You"}`
                : "Popular Rentals"}
            </h2>
            <p className="mt-0.5 text-sm text-[#737373]">
              {preferredLocation
                ? `Prioritized around ${preferredLocation.label}`
                : "Top gear available for peer-to-peer booking today."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {!preferredLocation && (
              <Button variant="accent" size="sm" onClick={onOpenLocationPicker}>
                <MapPinIcon size={14} /> Set Location
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => onSearchSubmit({})}
            >
              Map & Filter All <ArrowRightIcon size={13} />
            </Button>
          </div>
        </div>

        {loading ? (
          <CardSkeletonGrid
            count={4}
            columnsClass="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
          />
        ) : popularSlice.length === 0 ? (
          <EmptyState
            icon={<PackageIcon size={22} />}
            title="No Nearby Rentals Found Yet"
            description="No active listings matched this location radius yet. Clear the location filter or list your own gear nearby."
            action={
              <Button variant="primary" onClick={() => onSearchSubmit({})}>
                Explore All Rentals
              </Button>
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {popularSlice.map((item) => (
              <ListingCard key={item.id} item={item} />
            ))}
          </div>
        )}
      </section>

      {/* 4. Recently Listed */}
      {recentDisplay.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-extrabold tracking-tight text-[#242424] sm:text-2xl">
                Recently Listed
              </h2>
              <p className="mt-0.5 text-sm text-[#737373]">
                Newly added items ready for instant pickup or optional courier
                delivery.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onSearchSubmit({})}
            >
              View Full Catalog
            </Button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {recentDisplay.map((item) => (
              <ListingCard key={item.id} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* 5. Balanced Category Showcases (only rendered for >= 2 items to eliminate blank holes) */}
      {categoryShelves.map(({ category: cat, items: shelfItems }) => (
        <section
          key={cat.id}
          className="space-y-3.5 rounded-2xl border border-[#EAEAEA] bg-white p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FFF1BD] text-[#242424]">
                <CategoryIcon name={cat.icon_name} size={16} />
              </div>
              <div>
                <h3 className="text-base font-extrabold tracking-tight text-[#242424] sm:text-lg">
                  Explore {cat.name}
                </h3>
                {cat.description && (
                  <p className="text-xs text-[#737373]">{cat.description}</p>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={() => onSearchSubmit({ categoryId: cat.id })}
              className="inline-flex items-center gap-1 rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-1.5 text-xs font-semibold text-[#242424] transition hover:border-[#D99B00]"
            >
              See all {cat.name} <ArrowRightIcon size={13} />
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {shelfItems.slice(0, 4).map((item) => (
              <ListingCard key={item.id} item={item} />
            ))}
          </div>
        </section>
      ))}

      {/* 6. How Anytime Works */}
      <section className="rounded-3xl border border-[#EAEAEA] bg-white p-6 sm:p-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
              Simple & Protected Workflow
            </span>
            <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-[#242424]">
              How Anytime Works
            </h2>
            <p className="mt-1 text-sm text-[#737373]">
              Every booking uses transparent negotiations, Rental IDs,
              6-digit In-App Handover Codes, and condition photo evidence.
            </p>
          </div>
          <Button variant="outline" size="sm" onClick={() => onSearchSubmit({})}>
            Browse Near You
          </Button>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              step: "01",
              title: "Find nearby gear",
              desc: "Filter by category, dates, rate, and OpenStreetMap neighborhood proximity.",
              icon: <SearchIcon size={18} />,
            },
            {
              step: "02",
              title: "Request & negotiate",
              desc: "Propose dates, daily price, deposit, and independent pickup & return modes.",
              icon: <CalendarIcon size={18} />,
            },
            {
              step: "03",
              title: "Lock Rental Pass",
              desc: "Confirm agreed terms atomically to reserve calendar blocks and issue a Rental ID.",
              icon: <CheckCircleIcon size={18} />,
            },
            {
              step: "04",
              title: "Verified handover",
              desc: "Self-pickup or courier delivery verified via 6-digit In-App Handover Codes.",
              icon: <TruckIcon size={18} />,
            },
          ].map((card) => (
            <div
              key={card.step}
              className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8]/60 p-5"
            >
              <div className="flex items-center justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#F5C542] text-[#242424]">
                  {card.icon}
                </div>
                <span className="font-mono text-xs font-bold text-[#737373]">
                  STEP {card.step}
                </span>
              </div>
              <h3 className="mt-4 text-sm font-bold text-[#242424]">
                {card.title}
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#737373]">
                {card.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* 7. List Your Items CTA */}
      <section className="rounded-3xl border border-[#E9AD16] bg-[#FFF1BD] p-6 sm:p-10">
        <div className="flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl space-y-2.5">
            <span className="inline-block rounded-full border border-[#E9AD16]/40 bg-white px-3 py-1 text-xs font-bold text-[#242424]">
              One Account • Owner & Renter
            </span>
            <h2 className="text-2xl font-extrabold tracking-tight text-[#242424] sm:text-3xl">
              Own cameras, tools, or consoles sitting idle? List on Anytime.
            </h2>
            <p className="text-sm leading-relaxed text-[#242424]/80">
              Set your own daily pricing, refundable deposit, blackout dates, and
              optional courier legs. Exact handover addresses remain private until
              both parties confirm the rental.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="primary" size="lg" onClick={onListYourItem}>
              List Your Item
            </Button>
            <Button
              variant="outline"
              size="lg"
              onClick={() => onSearchSubmit({})}
            >
              Browse Marketplace
            </Button>
          </div>
        </div>
      </section>

      {/* 8. Footer */}
      <footer className="border-t border-[#EAEAEA] pt-8 text-sm text-[#737373]">
        <div className="grid gap-6 md:grid-cols-12 md:items-center">
          <div className="md:col-span-5">
            <p className="text-base font-extrabold text-[#242424]">
              Anytime — Rent what you need.
            </p>
            <p className="mt-1 text-xs text-[#737373]">
              Peer-to-peer rental marketplace • Interactive maps by MapLibre &
              OpenStreetMap
            </p>
          </div>
          <nav
            aria-label="Footer Links"
            className="flex flex-wrap gap-x-6 gap-y-2 text-xs font-semibold text-[#242424] md:col-span-7 md:justify-end"
          >
            <button
              type="button"
              onClick={() => setFooterDialogKey("about")}
              className="hover:text-[#D99B00]"
            >
              About
            </button>
            <button
              type="button"
              onClick={() => setFooterDialogKey("support")}
              className="hover:text-[#D99B00]"
            >
              Help and Support
            </button>
            <button
              type="button"
              onClick={() => setFooterDialogKey("guidelines")}
              className="hover:text-[#D99B00]"
            >
              Rental Guidelines
            </button>
            <button
              type="button"
              onClick={() => setFooterDialogKey("privacy")}
              className="hover:text-[#D99B00]"
            >
              Terms and Privacy
            </button>
            <button
              type="button"
              onClick={() => setFooterDialogKey("contact")}
              className="hover:text-[#D99B00]"
            >
              Contact
            </button>
          </nav>
        </div>
      </footer>

      {/* All 19 Categories Directory Modal */}
      <Modal
        open={allCategoriesOpen}
        onClose={() => setAllCategoriesOpen(false)}
        title={`All ${categories.length} Marketplace Categories`}
        subtitle="Select any main category or subcategory to filter live listings"
        maxWidth="2xl"
      >
        <div className="space-y-4">
          <div className="relative">
            <SearchIcon
              size={15}
              className="pointer-events-none absolute left-3 top-2.5 text-[#737373]"
            />
            <input
              value={directorySearch}
              onChange={(e) => setDirectorySearch(e.target.value)}
              placeholder="Filter categories or subcategories..."
              className="w-full rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] py-2 pl-9 pr-3 text-sm text-[#242424] focus:border-[#D99B00] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="grid max-h-[60vh] gap-3 overflow-y-auto pr-1 sm:grid-cols-2">
            {filteredDirectory.map((cat) => (
              <div
                key={cat.id}
                className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8]/50 p-3.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setAllCategoriesOpen(false);
                      onSearchSubmit({ categoryId: cat.id });
                    }}
                    className="flex items-center gap-2 text-left text-sm font-bold text-[#242424] hover:text-[#D99B00]"
                  >
                    <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#FFF1BD]">
                      <CategoryIcon name={cat.icon_name} size={14} />
                    </span>
                    <span>{cat.name}</span>
                  </button>
                  {cat.item_count > 0 && (
                    <Badge tone="accent">{cat.item_count}</Badge>
                  )}
                </div>
                {cat.subcategories.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {cat.subcategories.map((sub) => (
                      <button
                        key={sub.id}
                        type="button"
                        onClick={() => {
                          setAllCategoriesOpen(false);
                          onSearchSubmit({
                            categoryId: cat.id,
                            subcategoryId: sub.id,
                          });
                        }}
                        className="rounded-full border border-[#EAEAEA] bg-white px-2.5 py-1 text-[11px] font-medium text-[#242424] hover:border-[#D99B00] hover:bg-[#FFF1BD]/50"
                      >
                        {sub.name}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </Modal>

      <Modal
        open={Boolean(activeFooterInfo)}
        onClose={() => setFooterDialogKey(null)}
        title={activeFooterInfo?.title ?? "Information"}
        maxWidth="md"
      >
        <p className="text-sm leading-relaxed text-[#242424]">
          {activeFooterInfo?.body}
        </p>
        <div className="mt-4 flex justify-end">
          <Link
            href="/?tab=DISCOVERY"
            onClick={() => setFooterDialogKey(null)}
            className="inline-flex items-center rounded-xl bg-[#F5C542] px-4 py-2 text-xs font-semibold text-[#242424] hover:bg-[#E9AD16]"
          >
            Browse Rentals
          </Link>
        </div>
      </Modal>
    </div>
  );
}
