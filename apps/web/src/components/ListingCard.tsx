"use client";

import Link from "next/link";
import { useState } from "react";
import {
  CameraIcon,
  MapPinIcon,
  TruckIcon,
  useAuth,
} from "@anytime/design-system";
import type { ItemSummary } from "@anytime/shared-types";

export interface ListingCardProps {
  item: ItemSummary;
  highlighted?: boolean;
  onFocusMap?: (item: ItemSummary) => void;
}

export function ListingCard({
  item,
  highlighted = false,
  onFocusMap,
}: ListingCardProps) {
  const { client } = useAuth();
  const [imgFailed, setImgFailed] = useState(false);

  const images = (item.media ?? []).filter((m) => m.media_type === "IMAGE");
  const coverUrl =
    images[0] && !imgFailed ? client.resolveMediaUrl(images[0].media_url) : null;
  const hasDelivery = item.allows_delivery_pickup || item.allows_delivery_return;

  return (
    <article
      className={`group flex h-full flex-col overflow-hidden rounded-2xl border bg-white transition duration-200 hover:-translate-y-0.5 hover:shadow-card-hover ${
        highlighted
          ? "border-[#D99B00] ring-2 ring-[#F5C542]/70"
          : "border-[#EAEAEA] shadow-xs"
      }`}
    >
      <Link
        href={`/items/${item.id}`}
        className="relative block aspect-[4/3] w-full overflow-hidden bg-[#FFF9E8]"
      >
        {coverUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={coverUrl}
            alt={item.title}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-1.5 bg-[#FFF9E8] p-4 text-center">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E9AD16]/40 bg-[#FFF1BD] text-[#737373]">
              <CameraIcon size={18} />
            </div>
            <span className="text-[11px] font-medium text-[#737373]">
              No listing photo added
            </span>
          </div>
        )}

        {images.length > 1 && (
          <span className="absolute bottom-2.5 right-2.5 rounded-full bg-[#242424]/80 px-2 py-0.5 text-[10px] font-semibold text-white">
            1/{images.length} photos
          </span>
        )}
      </Link>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div>
          <div className="flex items-center justify-between gap-2 text-[11px] font-medium text-[#737373]">
            <span className="truncate">
              {item.subcategory_name ?? item.category}
            </span>
            <span
              className={`shrink-0 font-semibold ${
                item.is_active ? "text-[#166534]" : "text-[#737373]"
              }`}
            >
              {item.is_active ? "Available" : "Paused"}
            </span>
          </div>

          <Link href={`/items/${item.id}`} className="mt-1 block">
            <h3 className="line-clamp-2 min-h-[2.5rem] text-sm font-bold leading-snug text-[#242424] transition group-hover:text-[#D99B00]">
              {item.title}
            </h3>
          </Link>

          <p className="mt-1.5 flex items-center gap-1 text-xs text-[#737373]">
            <MapPinIcon size={12} className="shrink-0 text-[#D99B00]" />
            <span className="truncate">
              {item.neighborhood
                ? `${item.neighborhood}, ${item.city}`
                : item.city}
            </span>
            {item.distance_km != null && (
              <span className="shrink-0 font-semibold text-[#242424]">
                • {item.distance_km} km
              </span>
            )}
          </p>
        </div>

        <div className="mt-3.5 flex items-end justify-between gap-2 border-t border-[#EAEAEA] pt-3">
          <div>
            <p className="text-base font-extrabold leading-none text-[#242424] tabular-nums">
              ₹{(item.daily_rate_paise / 100).toLocaleString("en-IN")}
              <span className="text-xs font-normal text-[#737373]"> / day</span>
            </p>
            <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-[#737373]">
              <span>
                Dep. ₹{(item.security_deposit_paise / 100).toLocaleString("en-IN")}
              </span>
              {hasDelivery && (
                <span className="inline-flex items-center gap-0.5 rounded bg-[#FFF1BD] px-1.5 py-0.5 text-[10px] font-semibold text-[#7A5500]">
                  <TruckIcon size={10} /> Delivery
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {onFocusMap && (
              <button
                type="button"
                onClick={() => onFocusMap(item)}
                title="Highlight on map"
                aria-label={`Highlight ${item.title} on map`}
                className={`rounded-lg border p-2 transition ${
                  highlighted
                    ? "border-[#D99B00] bg-[#FFF1BD] text-[#242424]"
                    : "border-[#EAEAEA] bg-white text-[#737373] hover:border-[#D99B00] hover:bg-[#FFF9E8] hover:text-[#242424]"
                }`}
              >
                <MapPinIcon size={14} />
              </button>
            )}
            <Link
              href={`/items/${item.id}`}
              className="inline-flex items-center rounded-lg bg-[#F5C542] px-3 py-1.5 text-xs font-semibold text-[#242424] transition hover:bg-[#E9AD16]"
            >
              Rent
            </Link>
          </div>
        </div>
      </div>
    </article>
  );
}
