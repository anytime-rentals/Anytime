import type { ReactNode } from "react";

export type BadgeTone = "neutral" | "primary" | "accent" | "success" | "danger";

export interface BadgeProps {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-[#F2F4F5] text-[#34495E] border-[#DCE1E5]",
  primary: "bg-[#172B40] text-white border-[#172B40]",
  accent: "bg-[#D99A36]/15 text-[#8A5B12] border-[#D99A36]/40",
  success: "bg-[#1E7E4E]/10 text-[#155D39] border-[#1E7E4E]/30",
  danger: "bg-[#B9382C]/10 text-[#9B2B21] border-[#B9382C]/30",
};

export function Badge({
  tone = "neutral",
  children,
  className = "",
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-tight ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
