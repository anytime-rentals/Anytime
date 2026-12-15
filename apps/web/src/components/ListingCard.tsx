"use client";

import Link from "next/link";
import { useState } from "react";
import {
  Badge,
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
      className={`group flex flex-col overflow-hidden rounded-2xl border bg-white shadow-card transition duration-200 hover:-translate-y-0.5 hover:shadow-card-hover ${
        highlighted
          ? "border-[#D99B00] ring-2 ring-[#F5C542]/60"
          : "border-[#EAEAEA]"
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
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-[#FFF9E8] p-4 text-center text-[#737373]">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FFF1BD] text-[#242424]">
              <CameraIcon size={22} />
            </div>
            <span className="text-xs font-medium text-[#737373]">
              Owner photos pending
            </span>
          </div>
        )}

        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          <span className="rounded-full border border-[#EAEAEA] bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-[#242424] shadow-xs">
            {item.subcategory_name ?? item.category}
          </span>
        </div>

        <div className="absolute bottom-3 left-3">
          <Badge tone={item.is_active ? "success" : "neutral"}>
            {item.is_active ? "Available" : "Paused"}
          </Badge>
        </div>

        {images.length > 1 && (
          <span className="absolute bottom-3 right-3 rounded-full bg-[#242424]/80 px-2 py-0.5 text-[11px] font-medium text-white">
            {images.length} photos
          </span>
        )}
      </Link>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div>
          <Link href={`/items/${item.id}`} className="block">
            <h3 className="line-clamp-1 text-base font-bold text-[#242424] transition group-hover:text-[#D99B00]">
              {item.title}
            </h3>
          </Link>

          <p className="mt-1 flex items-center gap-1 text-xs text-[#737373]">
            <MapPinIcon size={12} />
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

          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <span className="rounded-full bg-[#FFF9E8] px-2 py-0.5 text-[11px] font-medium text-[#242424]">
              Self-Pickup
            </span>
            {hasDelivery && (
              <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF1BD] px-2 py-0.5 text-[11px] font-semibold text-[#7A5500]">
                <TruckIcon size={11} /> Delivery Option
              </span>
            )}
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-[#EAEAEA] pt-3">
          <div>
            <p className="text-base font-extrabold text-[#242424]">
              ₹{(item.daily_rate_paise / 100).toFixed(0)}
              <span className="text-xs font-normal text-[#737373]">
                {" "}
                / day
              </span>
            </p>
            <p className="text-[11px] text-[#737373]">
              Deposit ₹{(item.security_deposit_paise / 100).toFixed(0)}
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            {onFocusMap && (
              <button
                type="button"
                onClick={() => onFocusMap(item)}
                title="Highlight on map"
                className="rounded-xl border border-[#EAEAEA] bg-white p-2 text-[#737373] transition hover:border-[#D99B00] hover:bg-[#FFF9E8] hover:text-[#242424]"
              >
                <MapPinIcon size={14} />
              </button>
            )}
            <Link
              href={`/items/${item.id}`}
              className="inline-flex items-center rounded-xl bg-[#F5C542] px-3 py-1.5 text-xs font-semibold text-[#242424] transition hover:bg-[#E9AD16]"
            >
              View Item
            </Link>
          </div>
        </div>
      </div>
    </article>
  );
}
