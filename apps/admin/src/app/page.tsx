import { AppShell, Badge, Card } from "@anytime/design-system";
import type { DisputeStatus, MembershipPlanTier } from "@anytime/shared-types";

const planTiers: MembershipPlanTier[] = ["FREE", "PLUS", "PRO"];
const disputeStatuses: DisputeStatus[] = [
  "OPEN",
  "UNDER_REVIEW",
  "RESOLVED",
  "CLOSED",
];

export default function AdminFoundationPage() {
  return (
    <AppShell
      appName="Internal Admin"
      roleLabel="M0 Foundation"
      headerActions={<Badge tone="primary">Port 3002</Badge>}
    >
      <div className="grid gap-6 md:grid-cols-2">
        <Card
          title="Operations & Governance Console"
          subtitle="Membership configuration, disputes, and marketplace integrity"
        >
          <p className="text-sm leading-relaxed text-[#252B32]">
            Internal console for configurable membership plans, dispute
            adjudication with condition evidence, delivery partner onboarding,
            and Rental Pass auditing.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {planTiers.map((tier) => (
              <Badge key={tier} tone="accent">
                PLAN: {tier}
              </Badge>
            ))}
            {disputeStatuses.map((status) => (
              <Badge key={status} tone="neutral">
                {status}
              </Badge>
            ))}
          </div>
        </Card>

        <Card
          title="M0 Scope Notice"
          subtitle="Admin workflows scheduled for Milestone 6"
        >
          <ul className="space-y-2 text-sm text-[#34495E]">
            <li>Shares @anytime/design-system, shared-types, and api-client</li>
            <li>Isolated administrative surface with RBAC enforcement</li>
            <li>Configurable plans and dispute resolution planned in M5–M6</li>
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
