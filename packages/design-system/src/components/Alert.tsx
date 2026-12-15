import type { ReactNode } from "react";

export type AlertTone = "info" | "success" | "error";

export interface AlertProps {
  tone?: AlertTone;
  children: ReactNode;
  className?: string;
}

const alertStyles: Record<AlertTone, string> = {
  info: "border-[#34495E]/30 bg-[#F2F4F5] text-[#172B40]",
  success: "border-[#1E7E4E]/30 bg-[#1E7E4E]/10 text-[#1E7E4E]",
  error: "border-[#B9382C]/30 bg-[#B9382C]/10 text-[#B9382C]",
};

export function Alert({
  tone = "info",
  children,
  className = "",
}: AlertProps) {
  return (
    <div
      role="alert"
      className={`rounded-md border px-3.5 py-2.5 text-sm ${alertStyles[tone]} ${className}`}
    >
      {children}
    </div>
  );
}
