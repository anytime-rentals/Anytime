import type { ReactNode } from "react";

export type BadgeTone = "neutral" | "primary" | "accent" | "success" | "danger";

export interface BadgeProps {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-[#FFF9E8] text-[#242424] border-[#EAEAEA]",
  primary: "bg-[#F5C542] text-[#242424] border-[#E9AD16]",
  accent: "bg-[#FFF1BD] text-[#7A5500] border-[#E9AD16]/50",
  success: "bg-[#EAF7EE] text-[#166534] border-[#BBF7D0]",
  danger: "bg-[#FEECEB] text-[#9B2B21] border-[#FECACA]",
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
