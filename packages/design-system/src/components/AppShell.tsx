import type { ReactNode } from "react";
import { AnytimeLogo } from "./AnytimeLogo";
import { Badge } from "./Badge";

export interface AppShellProps {
  appName: string;
  roleLabel: string;
  children: ReactNode;
  headerActions?: ReactNode;
}

export function AppShell({
  appName,
  roleLabel,
  children,
  headerActions,
}: AppShellProps) {
  return (
    <div className="min-h-screen bg-[#FFF9E8] text-[#242424]">
      <header className="sticky top-0 z-30 border-b border-[#EAEAEA] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <AnytimeLogo size="sm" />
            <span className="text-[#EAEAEA]" aria-hidden="true">
              /
            </span>
            <span className="text-sm font-medium text-[#737373]">{appName}</span>
            <Badge tone="accent">{roleLabel}</Badge>
          </div>
          {headerActions && (
            <div className="flex flex-wrap items-center gap-2">
              {headerActions}
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">
        {children}
      </main>
    </div>
  );
}
