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
    <div className="min-h-screen overflow-x-clip bg-[#FFF9E8] text-[#242424]">
      <header className="sticky top-0 z-30 border-b border-[#EAEAEA] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
          <div className="flex min-w-0 flex-wrap items-center gap-2 sm:gap-3">
            <AnytimeLogo size="sm" />
            <span className="text-[#EAEAEA]" aria-hidden="true">
              /
            </span>
            <span className="text-sm font-semibold text-[#242424]">
              {appName}
            </span>
            <Badge tone="accent">{roleLabel}</Badge>
          </div>
          {headerActions && (
            <div className="flex flex-wrap items-center gap-2">
              {headerActions}
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto min-w-0 max-w-[1440px] px-4 py-5 sm:px-6 lg:px-8 lg:py-6">
        {children}
      </main>
    </div>
  );
}
