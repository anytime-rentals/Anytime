import { Card } from "@anytime/design-system";
import type {
  AdminDispute,
  AdminUserSummary,
  DeliveryJob,
  ItemSummary,
  RentalReview,
} from "@anytime/shared-types";

export interface AdminOverviewChartsProps {
  users: AdminUserSummary[];
  deliveryJobs: DeliveryJob[];
  disputes: AdminDispute[];
  reviews: RentalReview[];
  catalogItems: ItemSummary[];
}

function BarRow({
  label,
  count,
  total,
  colorClass,
}: {
  label: string;
  count: number;
  total: number;
  colorClass: string;
}) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-[#242424]">{label}</span>
        <span className="font-semibold text-[#242424]">
          {count}{" "}
          <span className="font-normal text-[#737373]">({pct}%)</span>
        </span>
      </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-[#FFF9E8]">
          <div
            className={`h-full rounded-full transition-all duration-300 ${colorClass}`}
            style={{ width: `${count > 0 ? Math.max(4, pct) : 0}%` }}
          />
        </div>
    </div>
  );
}

export function AdminOverviewCharts({
  users,
  deliveryJobs,
  disputes,
  reviews,
  catalogItems,
}: AdminOverviewChartsProps) {
  const jobTotal = deliveryJobs.length;
  const openJobs = deliveryJobs.filter(
    (j) => j.status === "PENDING_ASSIGNMENT" || j.status === "OFFERED",
  ).length;
  const activeJobs = deliveryJobs.filter((j) =>
    ["ACCEPTED", "PARTNER_TO_PICKUP", "ITEM_COLLECTED", "IN_TRANSIT"].includes(
      j.status,
    ),
  ).length;
  const doneJobs = deliveryJobs.filter(
    (j) => j.status === "DELIVERED" || j.status === "RETURNED_TO_ORIGIN",
  ).length;
  const failedJobs = deliveryJobs.filter(
    (j) => j.status === "FAILED" || j.status === "CANCELLED",
  ).length;

  const disputeTotal = disputes.length;
  const activeDisputes = disputes.filter(
    (d) =>
      d.status === "OPEN" ||
      d.status === "UNDER_REVIEW" ||
      d.status === "WAITING_FOR_INFORMATION",
  ).length;
  const resolvedDisputes = disputes.filter(
    (d) => d.status === "RESOLVED" || d.status === "CLOSED",
  ).length;
  const rejectedDisputes = disputes.filter(
    (d) => d.status === "REJECTED",
  ).length;

  const partners = users.filter((u) => u.roles.includes("DELIVERY_PARTNER"));
  const approvedPartners = partners.filter(
    (u) => u.delivery_approval_status === "APPROVED",
  ).length;
  const pendingPartners = partners.filter(
    (u) => u.delivery_approval_status === "PENDING",
  ).length;
  const publishedReviews = reviews.filter(
    (r) => r.moderation_status === "PUBLISHED",
  ).length;

  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <Card
        title="Delivery Leg Pipeline"
        subtitle={`${jobTotal} total recorded delivery job${jobTotal === 1 ? "" : "s"}`}
      >
        <div className="space-y-3">
          <BarRow
            label="Pending / Offered"
            count={openJobs}
            total={jobTotal}
            colorClass="bg-[#D99B00]"
          />
          <BarRow
            label="Accepted & In Transit"
            count={activeJobs}
            total={jobTotal}
            colorClass="bg-[#242424]"
          />
          <BarRow
            label="Completed Legs"
            count={doneJobs}
            total={jobTotal}
            colorClass="bg-[#166534]"
          />
          <BarRow
            label="Failed / Cancelled"
            count={failedJobs}
            total={jobTotal}
            colorClass="bg-[#B9382C]"
          />
        </div>
      </Card>

      <Card
        title="Dispute Adjudication Status"
        subtitle={`${disputeTotal} total dispute case${disputeTotal === 1 ? "" : "s"}`}
      >
        <div className="space-y-3">
          <BarRow
            label="Open / Under Review / Info Requested"
            count={activeDisputes}
            total={disputeTotal}
            colorClass="bg-[#D99B00]"
          />
          <BarRow
            label="Resolved / Closed"
            count={resolvedDisputes}
            total={disputeTotal}
            colorClass="bg-[#166534]"
          />
          <BarRow
            label="Rejected"
            count={rejectedDisputes}
            total={disputeTotal}
            colorClass="bg-[#737373]"
          />
        </div>
      </Card>

      <Card
        title="Platform Ecosystem Health"
        subtitle="Live marketplace catalog, partner onboarding & review trust"
      >
        <div className="space-y-3">
          <BarRow
            label="Approved Partners"
            count={approvedPartners}
            total={Math.max(1, partners.length)}
            colorClass="bg-[#166534]"
          />
          <BarRow
            label="Pending Partner Reviews"
            count={pendingPartners}
            total={Math.max(1, partners.length)}
            colorClass="bg-[#D99B00]"
          />
          <BarRow
            label="Published Reviews"
            count={publishedReviews}
            total={Math.max(1, reviews.length)}
            colorClass="bg-[#242424]"
          />
          <div className="flex items-center justify-between border-t border-[#FFF9E8] pt-2.5 text-xs">
            <span className="font-medium text-[#242424]">
              Active Public Listings
            </span>
            <span className="font-bold text-[#242424]">
              {catalogItems.length}
            </span>
          </div>
        </div>
      </Card>
    </div>
  );
}
