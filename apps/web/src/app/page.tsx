import { AppShell, Badge, Button, Card } from "@anytime/design-system";
import type { AccountCapability, FulfillmentMode } from "@anytime/shared-types";

const supportedCapabilities: AccountCapability[] = ["OWNER", "RENTER"];
const fulfillmentModes: FulfillmentMode[] = ["SELF", "DELIVERY"];

export default function WebFoundationPage() {
  return (
    <AppShell
      appName="Owner & Renter"
      roleLabel="M0 Foundation"
      headerActions={<Badge tone="primary">Port 3000</Badge>}
    >
      <div className="grid gap-6 md:grid-cols-2">
        <Card
          title="Peer-to-Peer Rental Marketplace"
          subtitle="Unified single-account workspace for Owners and Renters"
        >
          <p className="text-sm leading-relaxed text-[#252B32]">
            ANYTIME is a rental-only marketplace. One verified account supports
            listing items as an Owner and booking nearby items as a Renter with
            a unique Rental ID and Rental Pass per confirmed booking.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {supportedCapabilities.map((cap) => (
              <Badge key={cap} tone="accent">
                {cap}
              </Badge>
            ))}
            {fulfillmentModes.map((mode) => (
              <Badge key={mode} tone="neutral">
                {mode} FULFILLMENT
              </Badge>
            ))}
          </div>
          <div className="mt-5 flex gap-3">
            <Button variant="primary" disabled>
              Discovery (M2)
            </Button>
            <Button variant="outline" disabled>
              List Item (M2)
            </Button>
          </div>
        </Card>

        <Card
          title="M0 Architecture Status"
          subtitle="Shared packages wired and ready for Milestone 1"
        >
          <ul className="space-y-2 text-sm text-[#34495E]">
            <li>Design System: @anytime/design-system (Inter, #172B40 / #D99A36)</li>
            <li>Contracts: @anytime/shared-types</li>
            <li>API Client: @anytime/api-client</li>
            <li>Self-pickup and self-return enforced as permanent baseline</li>
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
