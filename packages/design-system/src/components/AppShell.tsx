import type { ReactNode } from "react";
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
    <div className="min-h-screen bg-[#F2F4F5] text-[#252B32]">
      <header className="sticky top-0 z-30 border-b border-[#DCE1E5] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#172B40] text-sm font-bold tracking-tight text-white shadow-xs">
              A
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-bold tracking-wider text-[#172B40]">
                  ANYTIME
                </span>
                <span className="text-[#C6CDD4]" aria-hidden="true">
                  /
                </span>
                <span className="text-sm font-medium text-[#34495E]">
                  {appName}
                </span>
                <Badge tone="accent">{roleLabel}</Badge>
              </div>
            </div>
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
