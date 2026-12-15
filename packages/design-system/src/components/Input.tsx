import type { InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  hint?: string;
}

export function Input({
  label,
  id,
  error,
  hint,
  className = "",
  ...props
}: InputProps) {
  const inputId = id ?? label.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return (
    <div className="space-y-1.5">
      <label
        htmlFor={inputId}
        className="block text-[11px] font-semibold uppercase tracking-wider text-[#737373]"
      >
        {label}
      </label>
      <input
        id={inputId}
        className={`w-full rounded-xl border bg-white px-3.5 py-2 text-sm text-[#242424] shadow-xs transition placeholder:text-[#737373]/75 hover:border-[#D99B00]/50 focus:border-[#D99B00] focus:outline-none focus:ring-2 focus:ring-[#F5C542]/45 disabled:cursor-not-allowed disabled:bg-[#FFF9E8] disabled:text-[#737373] ${
          error ? "border-[#B9382C]" : "border-[#EAEAEA]"
        } ${className}`}
        {...props}
      />
      {hint && !error && <p className="text-xs text-[#737373]">{hint}</p>}
      {error && <p className="text-xs font-medium text-[#B9382C]">{error}</p>}
    </div>
  );
}
