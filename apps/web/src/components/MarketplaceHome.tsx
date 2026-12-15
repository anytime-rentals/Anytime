"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import {
  ArrowRightIcon,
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
  const [showAllCategories, setShowAllCategories] = useState(false);
  const [footerDialogKey, setFooterDialogKey] = useState<string | null>(null);

  const visibleCategories = showAllCategories
    ? categories
    : categories.slice(0, 8);

  const combinedCatalog = Array.from(
    new Map(
      [...popularItems, ...recentItems].map((item) => [item.id, item]),
    ).values(),
  );

  const categoryShelves = categories
    .map((cat) => ({
      category: cat,
      items: combinedCatalog.filter(
        (item) =>
          item.category_id === cat.id ||
          item.category.toLowerCase() === cat.name.toLowerCase(),
      ),
    }))
    .filter((entry) => entry.items.length > 0)
    .slice(0, 3);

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
      {/* 1. Hero Section */}
      <section className="overflow-hidden rounded-3xl border border-[#E9AD16]/40 bg-white shadow-card">
        <div className="grid items-center gap-6 lg:grid-cols-12">
          <div className="space-y-5 p-6 sm:p-10 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#E9AD16]/60 bg-[#FFF1BD] px-3.5 py-1 text-xs font-semibold text-[#242424]">
              <ShieldCheckIcon size={14} className="text-[#D99B00]" />
              Rental-Only Peer-to-Peer Marketplace
            </div>

            <div className="space-y-3">
              <h1 className="text-3xl font-extrabold tracking-tight text-[#242424] sm:text-5xl">
                Rent what you need.
              </h1>
              <p className="max-w-xl text-sm leading-relaxed text-[#737373] sm:text-base">
                Borrow cameras, tools, consoles, outdoor gear, and home
                essentials from trusted neighbors nearby — always with
                transparent daily pricing, self-pickup, and optional doorstep
                delivery.
              </p>
            </div>

            <form
              onSubmit={handleHeroSearch}
              className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-2.5 shadow-xs"
            >
              <div className="grid gap-2 sm:grid-cols-12">
                <div className="relative sm:col-span-5">
                  <SearchIcon
                    size={16}
                    className="pointer-events-none absolute left-3 top-3 text-[#737373]"
                  />
                  <input
                    value={heroQuery}
                    onChange={(e) => setHeroQuery(e.target.value)}
                    placeholder="Cameras, drills, PS5, tents..."
                    aria-label="Search rentals"
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white py-2.5 pl-9 pr-3 text-sm text-[#242424] placeholder:text-[#737373] focus:border-[#D99B00] focus:outline-none"
                  />
                </div>

                <div className="sm:col-span-4">
                  <select
                    value={heroCategoryId}
                    onChange={(e) => setHeroCategoryId(e.target.value)}
                    aria-label="Choose category"
                    className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2.5 text-sm text-[#242424] focus:border-[#D99B00] focus:outline-none"
                  >
                    <option value="">All Categories</option>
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
                  <MapPinIcon size={14} className="text-[#D99B00]" />
                  {preferredLocation
                    ? `Near: ${preferredLocation.label}`
                    : "Choose or search your location for nearby items"}
                </button>
                <button
                  type="button"
                  onClick={() => onSearchSubmit({})}
                  className="inline-flex items-center gap-1 font-medium text-[#737373] hover:text-[#242424]"
                >
                  Open Map Discovery <ArrowRightIcon size={13} />
                </button>
              </div>
            </form>
          </div>

          <div className="relative h-64 bg-[#FFF9E8] sm:h-80 lg:col-span-5 lg:h-full lg:min-h-[380px]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/images/hero-marketplace.jpg"
              alt="Curated cameras, audio headphones, helmet, and tools available to rent on Anytime"
              className="h-full w-full object-cover"
            />
          </div>
        </div>
      </section>

      {/* 2. Shop by Category */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-xl font-extrabold tracking-tight text-[#242424] sm:text-2xl">
              Shop by Category
            </h2>
            <p className="mt-0.5 text-sm text-[#737373]">
              Explore {categories.length} structured categories managed directly
              in the marketplace catalog.
            </p>
          </div>
          {categories.length > 8 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowAllCategories((prev) => !prev)}
            >
              {showAllCategories
                ? "Show Top Categories"
                : `View All ${categories.length} Categories`}
            </Button>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-4">
          {visibleCategories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => onSearchSubmit({ categoryId: cat.id })}
              className="group flex flex-col overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white text-left shadow-card transition duration-200 hover:-translate-y-0.5 hover:border-[#E9AD16] hover:shadow-card-hover"
            >
              <div className="relative aspect-[4/3] w-full overflow-hidden bg-[#FFF9E8]">
                {cat.image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={cat.image_url}
                    alt={cat.name}
                    className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                  />
                ) : (
                  <div className="flex h-full w-full items-center justify-center bg-[#FFF9E8]">
                    <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-[#E9AD16]/40 bg-[#FFF1BD] text-[#242424] transition group-hover:scale-105">
                      <CategoryIcon name={cat.icon_name} size={28} />
                    </div>
                  </div>
                )}
              </div>
              <div className="flex flex-1 flex-col justify-between p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-bold text-[#242424] group-hover:text-[#D99B00]">
                    {cat.name}
                  </p>
                  <span className="mt-0.5 text-[#737373]">
                    <CategoryIcon name={cat.icon_name} size={14} />
                  </span>
                </div>
                <p className="mt-1 text-xs text-[#737373]">
                  {cat.subcategories.length > 0
                    ? `${cat.subcategories.length} subcategories`
                    : "Explore items"}
                  {cat.item_count > 0 ? ` • ${cat.item_count} listed` : ""}
                </p>
              </div>
            </button>
          ))}
        </div>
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
                ? `Sorted around ${preferredLocation.label}`
                : "Set your location to prioritize the closest rentals around you."}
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
              Browse Map & List
            </Button>
          </div>
        </div>

        {loading ? (
          <CardSkeletonGrid
            count={4}
            columnsClass="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
          />
        ) : popularItems.length === 0 ? (
          <EmptyState
            icon={<PackageIcon size={22} />}
            title="No Nearby Rentals Found Yet"
            description="No active listings matched this location radius yet. Clear the location filter or be the first owner to list an item nearby."
            action={
              <Button variant="primary" onClick={() => onSearchSubmit({})}>
                Explore All Rentals
              </Button>
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {popularItems.slice(0, 8).map((item) => (
              <ListingCard key={item.id} item={item} />
            ))}
          </div>
        )}
      </section>

      {/* 4. Recently Listed */}
      {recentItems.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-extrabold tracking-tight text-[#242424] sm:text-2xl">
                Recently Listed
              </h2>
              <p className="mt-0.5 text-sm text-[#737373]">
                Fresh listings added by verified peer owners.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onSearchSubmit({})}
            >
              View All Listings
            </Button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {recentItems.slice(0, 4).map((item) => (
              <ListingCard key={item.id} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* 5. Explore by Category Horizontal Shelves */}
      {categoryShelves.map(({ category: cat, items: shelfItems }) => (
        <section key={cat.id} className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#FFF1BD] text-[#242424]">
                <CategoryIcon name={cat.icon_name} size={16} />
              </div>
              <h3 className="text-lg font-extrabold tracking-tight text-[#242424]">
                Explore {cat.name}
              </h3>
            </div>
            <button
              type="button"
              onClick={() => onSearchSubmit({ categoryId: cat.id })}
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#242424] hover:text-[#D99B00]"
            >
              See all {cat.name} <ArrowRightIcon size={13} />
            </button>
          </div>

          <div className="no-scrollbar flex gap-4 overflow-x-auto pb-2">
            {shelfItems.slice(0, 6).map((item) => (
              <div key={item.id} className="w-[270px] shrink-0 sm:w-[290px]">
                <ListingCard item={item} />
              </div>
            ))}
          </div>
        </section>
      ))}

      {/* 6. How Anytime Works */}
      <section className="rounded-3xl border border-[#EAEAEA] bg-white p-6 shadow-card sm:p-8">
        <div className="max-w-2xl">
          <span className="text-xs font-bold uppercase tracking-wider text-[#D99B00]">
            Simple & Protected Workflow
          </span>
          <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-[#242424]">
            How Anytime Works
          </h2>
          <p className="mt-1 text-sm text-[#737373]">
            Built around clear agreements, Rental Passes, In-App Handover Codes,
            and condition photo proof.
          </p>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              step: "01",
              title: "Find an item",
              desc: "Filter by category, dates, price, and OpenStreetMap neighborhood proximity.",
              icon: <SearchIcon size={18} />,
            },
            {
              step: "02",
              title: "Request a rental",
              desc: "Propose dates, daily rate, deposit, and independent pickup & return modes.",
              icon: <CalendarIcon size={18} />,
            },
            {
              step: "03",
              title: "Agree on terms",
              desc: "Negotiate openly with immutable offers to lock dates and generate a Rental ID.",
              icon: <CheckCircleIcon size={18} />,
            },
            {
              step: "04",
              title: "Collect and return",
              desc: "Self-pickup or optional courier delivery with 6-digit In-App Handover Codes.",
              icon: <TruckIcon size={18} />,
            },
          ].map((card) => (
            <div
              key={card.step}
              className="rounded-2xl border border-[#EAEAEA] bg-[#FFF9E8] p-5"
            >
              <div className="flex items-center justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F5C542] text-[#242424]">
                  {card.icon}
                </div>
                <span className="font-mono text-xs font-bold text-[#737373]">
                  STEP {card.step}
                </span>
              </div>
              <h3 className="mt-4 text-base font-bold text-[#242424]">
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
      <section className="rounded-3xl border border-[#E9AD16] bg-[#FFF1BD] p-6 shadow-card sm:p-10">
        <div className="flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl space-y-2">
            <span className="inline-block rounded-full bg-white px-3 py-1 text-xs font-bold text-[#242424]">
              Turn Unused Gear Into Recurring Income
            </span>
            <h2 className="text-2xl font-extrabold tracking-tight text-[#242424] sm:text-3xl">
              Own quality gear sitting idle? List it on Anytime.
            </h2>
            <p className="text-sm leading-relaxed text-[#242424]/80">
              Your single Anytime account supports both renting and owning. Set
              your daily price, security deposit, blocked calendar dates, and
              whether delivery legs are optional — while keeping your exact
              handover address private until confirmation.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="primary" size="lg" onClick={onListYourItem}>
              List Your Item
            </Button>
            <Link
              href="#top"
              onClick={(e) => {
                e.preventDefault();
                onSearchSubmit({});
              }}
              className="inline-flex items-center rounded-xl border border-[#242424]/20 bg-white px-5 py-2.5 text-sm font-semibold text-[#242424] transition hover:bg-[#FFF9E8]"
            >
              Browse Marketplace
            </Link>
          </div>
        </div>
      </section>

      {/* 8. Footer */}
      <footer className="border-t border-[#EAEAEA] pt-8 text-sm text-[#737373]">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div>
            <p className="text-base font-extrabold text-[#242424]">
              Anytime — Rent what you need.
            </p>
            <p className="mt-1 text-xs text-[#737373]">
              Peer-to-peer rental marketplace • Maps powered by OpenStreetMap &
              Nominatim
            </p>
          </div>
          <nav
            aria-label="Footer Links"
            className="flex flex-wrap gap-4 text-xs font-semibold text-[#242424]"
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

      <Modal
        open={Boolean(activeFooterInfo)}
        onClose={() => setFooterDialogKey(null)}
        title={activeFooterInfo?.title ?? "Information"}
        maxWidth="md"
      >
        <p className="text-sm leading-relaxed text-[#242424]">
          {activeFooterInfo?.body}
        </p>
      </Modal>
    </div>
  );
}
