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
      <header className="border-b border-[#DCE1E5] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#172B40] text-sm font-bold tracking-tight text-white">
              A
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-wide text-[#172B40]">
                  ANYTIME
                </span>
                <span className="text-sm font-medium text-[#34495E]">
                  / {appName}
                </span>
              </div>
            </div>
            <Badge tone="accent">{roleLabel}</Badge>
          </div>
          {headerActions && <div className="flex items-center gap-2">{headerActions}</div>}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">{children}</main>
    </div>
  );
}
