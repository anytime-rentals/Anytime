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
      className={`flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#E9AD16]/60 bg-white px-6 py-10 text-center ${className}`}
    >
      {icon && (
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FFF1BD] text-[#242424]">
          {icon}
        </div>
      )}
      <h3 className="text-base font-bold text-[#242424]">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-[#737373]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
