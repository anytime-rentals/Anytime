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
    "bg-[#F5C542] text-[#242424] font-semibold hover:bg-[#E9AD16] active:bg-[#D99B00] border border-[#E9AD16]/60 shadow-xs",
  secondary:
    "bg-[#242424] text-white font-medium hover:bg-[#383838] active:bg-[#171717] border border-transparent shadow-xs",
  accent:
    "bg-[#FFF1BD] text-[#242424] font-semibold hover:bg-[#F5C542] border border-[#E9AD16]/60 shadow-xs",
  outline:
    "bg-white text-[#242424] font-medium border border-[#EAEAEA] hover:border-[#D99B00]/60 hover:bg-[#FFF9E8] active:bg-[#FFF1BD]/50 shadow-xs",
  ghost:
    "bg-transparent text-[#737373] font-medium border border-transparent hover:bg-[#FFF1BD]/60 hover:text-[#242424]",
  danger:
    "bg-[#B9382C] text-white font-medium hover:bg-[#a12f25] active:bg-[#8d271e] border border-transparent shadow-xs",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-xs gap-1.5 rounded-lg",
  md: "px-4 py-2 text-sm gap-2 rounded-xl",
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
      className={`inline-flex items-center justify-center transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[#D99B00]/60 focus:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 ${sizeClasses[size]} ${variantClasses[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
