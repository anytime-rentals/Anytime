import { AppShell, Badge, Card } from "@anytime/design-system";
import type { DeliveryLegStatus, DeliveryLegType } from "@anytime/shared-types";

const legTypes: DeliveryLegType[] = ["PICKUP", "RETURN"];
const legStates: DeliveryLegStatus[] = [
  "REQUESTED",
  "ASSIGNED",
  "EN_ROUTE",
  "COMPLETED",
];

export default function DeliveryFoundationPage() {
  return (
    <AppShell
      appName="Delivery Partner"
      roleLabel="M0 Foundation"
      headerActions={<Badge tone="primary">Port 3001</Badge>}
    >
      <div className="grid gap-6 md:grid-cols-2">
        <Card
          title="Partner Dispatch Workspace"
          subtitle="Independent pickup and return leg execution"
        >
          <p className="text-sm leading-relaxed text-[#252B32]">
            Delivery is strictly optional on ANYTIME. Partners receive discrete
            pickup or return legs with OTP handover verification and condition
            evidence capture.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {legTypes.map((leg) => (
              <Badge key={leg} tone="accent">
                {leg} LEG
              </Badge>
            ))}
            {legStates.map((state) => (
              <Badge key={state} tone="neutral">
                {state}
              </Badge>
            ))}
          </div>
        </Card>

        <Card
          title="M0 Scope Notice"
          subtitle="Partner workflows scheduled for Milestone 4"
        >
          <ul className="space-y-2 text-sm text-[#34495E]">
            <li>Shares @anytime/design-system, shared-types, and api-client</li>
            <li>Isolated interface from Owner/Renter web application</li>
            <li>OTP verification and photo evidence hooks planned in M4</li>
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
