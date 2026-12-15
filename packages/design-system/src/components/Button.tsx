import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "accent" | "outline";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  children: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-[#172B40] text-white hover:bg-[#1f3954] border border-transparent",
  secondary:
    "bg-[#34495E] text-white hover:bg-[#3f5870] border border-transparent",
  accent:
    "bg-[#D99A36] text-[#172B40] font-semibold hover:bg-[#c88b2a] border border-transparent",
  outline:
    "bg-white text-[#172B40] border border-[#DCE1E5] hover:bg-[#F2F4F5]",
};

export function Button({
  variant = "primary",
  className = "",
  type = "button",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center rounded-md px-4 py-2 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#D99A36] focus:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none ${variantClasses[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
