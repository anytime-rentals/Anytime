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
  neutral: "text-[#172B40]",
  primary: "text-[#172B40]",
  accent: "text-[#B57514]",
  success: "text-[#1E7E4E]",
  danger: "text-[#B9382C]",
};

const iconBgClasses: Record<StatCardTone, string> = {
  neutral: "bg-[#F2F4F5] text-[#34495E]",
  primary: "bg-[#172B40]/10 text-[#172B40]",
  accent: "bg-[#D99A36]/15 text-[#9C6512]",
  success: "bg-[#1E7E4E]/10 text-[#1E7E4E]",
  danger: "bg-[#B9382C]/10 text-[#B9382C]",
};

export function StatCard({
  label,
  value,
  hint,
  tone = "neutral",
  icon,
}: StatCardProps) {
  return (
    <div className="rounded-xl border border-[#DCE1E5] bg-white p-4 shadow-card transition hover:border-[#C6CDD4]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#5C6873]">
            {label}
          </p>
          <p
            className={`mt-1.5 text-2xl font-bold tracking-tight ${valueToneClasses[tone]}`}
          >
            {value}
          </p>
          {hint && <p className="mt-1 text-xs text-[#5C6873]">{hint}</p>}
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
