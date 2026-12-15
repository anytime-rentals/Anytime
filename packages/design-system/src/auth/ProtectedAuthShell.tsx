"use client";

import type { ReactNode } from "react";
import type { UserRole } from "@anytime/shared-types";
import { Alert } from "../components/Alert";
import { AppShell } from "../components/AppShell";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { useAuth } from "./AuthContext";
import { AuthPanel } from "./AuthPanel";

export interface ProtectedAuthShellProps {
  appName: string;
  roleLabel: string;
  allowedRoles: UserRole[];
  allowRegistration: boolean;
  registrationType?: "STANDARD" | "DELIVERY_PARTNER";
  allowRoleSwitch?: boolean;
  children: ReactNode;
}

export function ProtectedAuthShell({
  appName,
  roleLabel,
  allowedRoles,
  allowRegistration,
  registrationType = "STANDARD",
  allowRoleSwitch = false,
  children,
}: ProtectedAuthShellProps) {
  const { user, isLoading, logout, switchRole } = useAuth();

  const headerActions = user ? (
    <div className="flex flex-wrap items-center gap-2">
      <Badge tone="primary">{user.active_role}</Badge>
      {allowRoleSwitch &&
        user.roles.includes("OWNER") &&
        user.roles.includes("RENTER") && (
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              void switchRole(user.active_role === "OWNER" ? "RENTER" : "OWNER")
            }
          >
            Switch to {user.active_role === "OWNER" ? "Renter" : "Owner"}
          </Button>
        )}
      <Button variant="secondary" size="sm" onClick={() => void logout(false)}>
        Sign Out
      </Button>
    </div>
  ) : (
    <Badge tone="neutral">Signed Out</Badge>
  );

  if (isLoading) {
    return (
      <AppShell appName={appName} roleLabel={roleLabel}>
        <Card title="Verifying session">
          <p className="text-sm text-[#737373]">
            Checking your active authentication session...
          </p>
        </Card>
      </AppShell>
    );
  }

  if (!user) {
    return (
      <AppShell
        appName={appName}
        roleLabel={roleLabel}
        headerActions={headerActions}
      >
        <div className="mx-auto max-w-md py-4">
          <AuthPanel
            appName={appName}
            allowRegistration={allowRegistration}
            registrationType={registrationType}
          />
        </div>
      </AppShell>
    );
  }

  const hasPermission = user.roles.some((role) => allowedRoles.includes(role));
  if (!hasPermission) {
    return (
      <AppShell
        appName={appName}
        roleLabel={roleLabel}
        headerActions={headerActions}
      >
        <Card
          title="Access Restricted"
          subtitle="Your signed-in account does not hold the required role for this interface"
        >
          <Alert tone="error" className="mb-4">
            Signed in as <strong>{user.email}</strong> with roles:{" "}
            {user.roles.join(", ")}. Required role: {allowedRoles.join(" or ")}.
          </Alert>
          <Button variant="primary" onClick={() => void logout(false)}>
            Sign Out and Switch Account
          </Button>
        </Card>
      </AppShell>
    );
  }

  return (
    <AppShell
      appName={appName}
      roleLabel={roleLabel}
      headerActions={headerActions}
    >
      {children}
    </AppShell>
  );
}
