import type { ReactNode } from "react";
import { AlertCircleIcon, CheckCircleIcon } from "./Icons";

export type AlertTone = "info" | "success" | "error";

export interface AlertProps {
  tone?: AlertTone;
  children: ReactNode;
  className?: string;
}

const alertStyles: Record<AlertTone, string> = {
  info: "border-[#34495E]/25 bg-[#F8FAFB] text-[#172B40]",
  success: "border-[#1E7E4E]/30 bg-[#1E7E4E]/10 text-[#155D39]",
  error: "border-[#B9382C]/30 bg-[#B9382C]/10 text-[#8F281E]",
};

export function Alert({
  tone = "info",
  children,
  className = "",
}: AlertProps) {
  return (
    <div
      role="alert"
      className={`flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm shadow-xs ${alertStyles[tone]} ${className}`}
    >
      <span className="mt-0.5 shrink-0">
        {tone === "success" ? (
          <CheckCircleIcon size={16} />
        ) : (
          <AlertCircleIcon size={16} />
        )}
      </span>
      <div className="min-w-0 flex-1 leading-relaxed">{children}</div>
    </div>
  );
}
