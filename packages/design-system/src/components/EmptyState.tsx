import type { ReactNode } from "react";

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className = "",
}: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-xl border border-dashed border-[#C6CDD4] bg-white px-6 py-10 text-center ${className}`}
    >
      {icon && (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-[#F2F4F5] text-[#34495E]">
          {icon}
        </div>
      )}
      <h3 className="text-base font-semibold text-[#172B40]">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-[#5C6873]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
