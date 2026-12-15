import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "accent"
  | "outline"
  | "ghost"
  | "danger";

export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-[#172B40] text-white hover:bg-[#1e3854] active:bg-[#132334] border border-transparent shadow-xs",
  secondary:
    "bg-[#34495E] text-white hover:bg-[#3f5870] active:bg-[#2c3e50] border border-transparent shadow-xs",
  accent:
    "bg-[#D99A36] text-[#172B40] font-semibold hover:bg-[#c88b2a] active:bg-[#b57d22] border border-transparent shadow-xs",
  outline:
    "bg-white text-[#172B40] border border-[#DCE1E5] hover:border-[#C6CDD4] hover:bg-[#F8FAFB] active:bg-[#F2F4F5] shadow-xs",
  ghost:
    "bg-transparent text-[#34495E] border border-transparent hover:bg-[#F2F4F5] hover:text-[#172B40]",
  danger:
    "bg-[#B9382C] text-white hover:bg-[#a12f25] active:bg-[#8d271e] border border-transparent shadow-xs",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-xs gap-1.5 rounded-lg",
  md: "px-4 py-2 text-sm gap-2 rounded-lg",
  lg: "px-5 py-2.5 text-sm gap-2 rounded-xl",
};

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center font-medium transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[#D99A36]/70 focus:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 ${sizeClasses[size]} ${variantClasses[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
