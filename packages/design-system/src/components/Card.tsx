import type { HTMLAttributes, ReactNode } from "react";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  title?: string;
  subtitle?: string;
  headerExtra?: ReactNode;
  children: ReactNode;
}

export function Card({
  title,
  subtitle,
  headerExtra,
  className = "",
  children,
  ...props
}: CardProps) {
  return (
    <section
      className={`rounded-xl border border-[#EAEAEA] bg-white p-5 shadow-xs ${className}`}
      {...props}
    >
      {(title || subtitle || headerExtra) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-[#EAEAEA] pb-3">
          <div className="min-w-0 flex-1">
            {title && (
              <h2 className="text-base font-bold tracking-tight text-[#242424]">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs leading-relaxed text-[#737373]">
                {subtitle}
              </p>
            )}
          </div>
          {headerExtra && <div className="shrink-0">{headerExtra}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
