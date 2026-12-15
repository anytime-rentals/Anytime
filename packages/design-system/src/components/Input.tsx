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
        className="block text-[11px] font-semibold uppercase tracking-wider text-[#34495E]"
      >
        {label}
      </label>
      <input
        id={inputId}
        className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-[#252B32] shadow-xs transition placeholder:text-[#5C6873]/80 hover:border-[#C6CDD4] focus:border-[#172B40] focus:outline-none focus:ring-2 focus:ring-[#D99A36]/35 disabled:cursor-not-allowed disabled:bg-[#F2F4F5] disabled:text-[#5C6873] ${
          error ? "border-[#B9382C]" : "border-[#DCE1E5]"
        } ${className}`}
        {...props}
      />
      {hint && !error && <p className="text-xs text-[#5C6873]">{hint}</p>}
      {error && <p className="text-xs font-medium text-[#B9382C]">{error}</p>}
    </div>
  );
}
