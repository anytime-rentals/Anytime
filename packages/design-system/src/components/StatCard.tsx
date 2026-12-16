import type { ReactNode } from "react";

export type StatCardTone = "neutral" | "primary" | "accent" | "success" | "danger";

export interface StatCardProps {
  label: string;
  value: string | number;
  hint?: string;
  tone?: StatCardTone;
  icon?: ReactNode;
}

const valueToneClasses: Record<StatCardTone, string> = {
  neutral: "text-[#242424]",
  primary: "text-[#242424]",
  accent: "text-[#B45309]",
  success: "text-[#166534]",
  danger: "text-[#B9382C]",
};

const iconBgClasses: Record<StatCardTone, string> = {
  neutral: "bg-[#FFF9E8] text-[#737373]",
  primary: "bg-[#FFF1BD] text-[#242424]",
  accent: "bg-[#F5C542]/30 text-[#7A5500]",
  success: "bg-[#EAF7EE] text-[#166534]",
  danger: "bg-[#FEECEB] text-[#B9382C]",
};

export function StatCard({
  label,
  value,
  hint,
  tone = "neutral",
  icon,
}: StatCardProps) {
  return (
    <div className="rounded-xl border border-[#EAEAEA] bg-white p-4 transition hover:border-[#D99B00]/50">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
            {label}
          </p>
          <p
            className={`mt-1.5 text-2xl font-bold tracking-tight tabular-nums ${valueToneClasses[tone]}`}
          >
            {value}
          </p>
          {hint && <p className="mt-1 text-xs text-[#737373]">{hint}</p>}
        </div>
        {icon && (
          <div
            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${iconBgClasses[tone]}`}
          >
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}
