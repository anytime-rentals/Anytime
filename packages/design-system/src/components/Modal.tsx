"use client";

import { useEffect, type ReactNode } from "react";
import { XIcon } from "./Icons";

export interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  maxWidth?: "md" | "lg" | "xl" | "2xl";
  headerExtra?: ReactNode;
  children: ReactNode;
}

const maxWidthClasses: Record<NonNullable<ModalProps["maxWidth"]>, string> = {
  md: "max-w-lg",
  lg: "max-w-2xl",
  xl: "max-w-4xl",
  "2xl": "max-w-5xl",
};

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  maxWidth = "xl",
  headerExtra,
  children,
}: ModalProps) {
  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-[#242424]/50 p-0 backdrop-blur-[1px] sm:items-center sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-2xl border border-[#EAEAEA] bg-white shadow-xl sm:rounded-2xl ${maxWidthClasses[maxWidth]}`}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[#EAEAEA] bg-[#FFF9E8] px-5 py-4">
          <div className="min-w-0">
            <h2 className="truncate text-lg font-bold text-[#242424]">
              {title}
            </h2>
            {subtitle && (
              <p className="mt-0.5 truncate text-xs text-[#737373]">
                {subtitle}
              </p>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {headerExtra}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close modal"
              className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-[#EAEAEA] bg-white text-[#737373] transition hover:bg-[#FFF1BD] hover:text-[#242424] focus:outline-none focus:ring-2 focus:ring-[#D99B00]/40"
            >
              <XIcon size={16} />
            </button>
          </div>
        </div>
        <div className="overflow-y-auto px-5 py-5">{children}</div>
      </div>
    </div>
  );
}
