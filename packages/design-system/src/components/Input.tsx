import type { InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export function Input({
  label,
  id,
  error,
  className = "",
  ...props
}: InputProps) {
  const inputId = id ?? label.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return (
    <div className="space-y-1">
      <label
        htmlFor={inputId}
        className="block text-xs font-semibold uppercase tracking-wide text-[#34495E]"
      >
        {label}
      </label>
      <input
        id={inputId}
        className={`w-full rounded-md border bg-white px-3 py-2 text-sm text-[#252B32] placeholder-[#5C6873] focus:border-[#172B40] focus:outline-none focus:ring-2 focus:ring-[#D99A36]/40 ${
          error ? "border-[#B9382C]" : "border-[#DCE1E5]"
        } ${className}`}
        {...props}
      />
      {error && <p className="text-xs text-[#B9382C]">{error}</p>}
    </div>
  );
}
