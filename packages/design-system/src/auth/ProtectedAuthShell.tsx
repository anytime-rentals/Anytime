"use client";

import type { ReactNode } from "react";
import type { UserRole } from "@anytime/shared-types";
import { Alert } from "../components/Alert";
import { AppShell } from "../components/AppShell";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { CheckCircleIcon, ShieldCheckIcon, TruckIcon } from "../components/Icons";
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
    const isPartner = registrationType === "DELIVERY_PARTNER";
    const isAdmin = !allowRegistration && allowedRoles.includes("ADMIN");

    return (
      <AppShell
        appName={appName}
        roleLabel={roleLabel}
        headerActions={headerActions}
      >
        <div className="mx-auto grid max-w-5xl items-center gap-8 py-8 lg:grid-cols-12 lg:py-14">
          <div className="space-y-5 lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#E9AD16]/60 bg-[#FFF1BD] px-3 py-1 text-xs font-semibold text-[#242424]">
              {isPartner ? (
                <TruckIcon size={14} className="text-[#D99B00]" />
              ) : (
                <ShieldCheckIcon size={14} className="text-[#D99B00]" />
              )}
              <span>{roleLabel}</span>
            </div>

            <h1 className="text-3xl font-extrabold tracking-tight text-[#242424] sm:text-4xl">
              {isPartner
                ? "Anytime Courier & Pickup Operations"
                : isAdmin
                  ? "Anytime Marketplace Operations & Trust"
                  : `Welcome to ${appName}`}
            </h1>

            <p className="text-sm leading-relaxed text-[#737373] sm:text-base">
              {isPartner
                ? "Accept optional rental pickup and return legs in your service area, verify handovers with 6-digit In-App Codes, and stream live GPS updates during active transit."
                : isAdmin
                  ? "Review partner KYC onboarding, moderate catalog categories and listings, monitor active rental lifecycles, and resolve evidence-backed disputes."
                  : "Sign in to access your Anytime workspace."}
            </p>

            <div className="space-y-2.5 rounded-xl border border-[#EAEAEA] bg-white p-4 text-xs text-[#242424]">
              {(isPartner
                ? [
                    "Independent PICKUP and RETURN transport legs linked to Rental ID",
                    "Privacy-preserving neighborhoods until job acceptance unlocks route addresses",
                    "Browser GPS location sharing restricted strictly to active jobs",
                  ]
                : isAdmin
                  ? [
                      "Role-guarded console (public Admin registration permanently disabled)",
                      "Audit-logged moderation across categories, listings, pricing, and disputes",
                      "Private internal investigation notes hidden from marketplace participants",
                    ]
                  : [
                      "Unified peer-to-peer rental access",
                      "6-digit In-App Handover Codes for every physical exchange",
                    ]
              ).map((point) => (
                <div key={point} className="flex items-start gap-2">
                  <CheckCircleIcon
                    size={15}
                    className="mt-0.5 shrink-0 text-[#166534]"
                  />
                  <span>{point}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-6">
            <AuthPanel
              appName={appName}
              allowRegistration={allowRegistration}
              registrationType={registrationType}
            />
          </div>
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
