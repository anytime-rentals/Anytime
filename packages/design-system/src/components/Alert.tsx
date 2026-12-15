import type { ReactNode } from "react";
import { AlertCircleIcon, CheckCircleIcon } from "./Icons";

export type AlertTone = "info" | "success" | "error";

export interface AlertProps {
  tone?: AlertTone;
  children: ReactNode;
  className?: string;
}

const alertStyles: Record<AlertTone, string> = {
  info: "border-[#E9AD16]/40 bg-[#FFF1BD]/60 text-[#242424]",
  success: "border-[#BBF7D0] bg-[#EAF7EE] text-[#166534]",
  error: "border-[#FECACA] bg-[#FEECEB] text-[#9B2B21]",
};

export function Alert({
  tone = "info",
  children,
  className = "",
}: AlertProps) {
  return (
    <div
      role="alert"
      className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm shadow-xs ${alertStyles[tone]} ${className}`}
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
