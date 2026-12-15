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
    <div className="rounded-2xl border border-[#EAEAEA] bg-white p-4 shadow-card transition hover:border-[#E9AD16]/60">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
            {label}
          </p>
          <p
            className={`mt-1.5 text-2xl font-bold tracking-tight ${valueToneClasses[tone]}`}
          >
            {value}
          </p>
          {hint && <p className="mt-1 text-xs text-[#737373]">{hint}</p>}
        </div>
        {icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${iconBgClasses[tone]}`}
          >
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}
