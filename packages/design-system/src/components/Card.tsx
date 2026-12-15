import type { HTMLAttributes, ReactNode } from "react";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  title?: string;
  subtitle?: string;
  children: ReactNode;
}

export function Card({
  title,
  subtitle,
  className = "",
  children,
  ...props
}: CardProps) {
  return (
    <section
      className={`rounded-lg border border-[#DCE1E5] bg-white p-5 shadow-sm ${className}`}
      {...props}
    >
      {(title || subtitle) && (
        <header className="mb-3 border-b border-[#F2F4F5] pb-3">
          {title && (
            <h2 className="text-base font-semibold text-[#172B40]">{title}</h2>
          )}
          {subtitle && (
            <p className="mt-0.5 text-sm text-[#5C6873]">{subtitle}</p>
          )}
        </header>
      )}
      {children}
    </section>
  );
}
