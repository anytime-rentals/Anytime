"use client";

import { useState } from "react";
import { CameraIcon, PackageIcon } from "@anytime/design-system";
import type { ItemSummary } from "@anytime/shared-types";

export interface ListingVisualProps {
  item: Pick<ItemSummary, "title" | "category" | "media">;
  heightClass?: string;
  selectedIndex?: number;
  className?: string;
}

const categoryGradients: Array<{ match: string; bg: string; label: string }> = [
  {
    match: "camera",
    bg: "from-[#172B40] via-[#243E59] to-[#34495E]",
    label: "Camera & Optics",
  },
  {
    match: "audio",
    bg: "from-[#22364A] via-[#34495E] to-[#4A627A]",
    label: "Audio & Studio",
  },
  {
    match: "tool",
    bg: "from-[#2C3E50] via-[#34495E] to-[#51677D]",
    label: "Tools & Hardware",
  },
  {
    match: "camp",
    bg: "from-[#1A3B36] via-[#254D46] to-[#34655D]",
    label: "Outdoor & Gear",
  },
];

export function ListingVisual({
  item,
  heightClass = "h-44",
  selectedIndex = 0,
  className = "",
}: ListingVisualProps) {
  const images = (item.media ?? []).filter((m) => m.media_type === "IMAGE");
  const activeMedia = images[selectedIndex] ?? images[0];
  const [imgFailed, setImgFailed] = useState(false);

  const lowerCat = item.category.toLowerCase();
  const palette = categoryGradients.find((c) => lowerCat.includes(c.match)) ?? {
    bg: "from-[#172B40] via-[#2B435C] to-[#34495E]",
    label: item.category,
  };

  if (activeMedia && !imgFailed) {
    return (
      <div
        className={`relative w-full overflow-hidden bg-[#E5E9ED] ${heightClass} ${className}`}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={activeMedia.media_url}
          alt={item.title}
          onError={() => setImgFailed(true)}
          className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
        />
        {images.length > 1 && (
          <span className="absolute bottom-2.5 right-2.5 inline-flex items-center gap-1 rounded-full bg-[#172B40]/80 px-2.5 py-0.5 text-[11px] font-medium text-white backdrop-blur-xs">
            <CameraIcon size={12} /> {images.length} photos
          </span>
        )}
      </div>
    );
  }

  return (
    <div
      className={`relative flex w-full flex-col justify-between overflow-hidden bg-gradient-to-br p-4 text-white ${palette.bg} ${heightClass} ${className}`}
    >
      <div className="flex items-center justify-between">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-2.5 py-1 text-[11px] font-medium text-white/95">
          <PackageIcon size={12} /> {palette.label}
        </span>
        <span className="rounded-full bg-[#D99A36]/20 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#F4C46D]">
          Rental Only
        </span>
      </div>
      <div className="flex items-end justify-between gap-3">
        <p className="line-clamp-2 text-sm font-semibold leading-snug text-white/95">
          {item.title}
        </p>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 text-white/80">
          <CameraIcon size={20} />
        </div>
      </div>
    </div>
  );
}
