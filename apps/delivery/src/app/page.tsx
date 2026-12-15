"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Input,
  ProtectedAuthShell,
  useAuth,
} from "@anytime/design-system";

export default function DeliveryWorkspacePage() {
  return (
    <ProtectedAuthShell
      appName="Delivery Partner"
      roleLabel="Partner Portal"
      allowedRoles={["DELIVERY_PARTNER"]}
      allowRegistration
      registrationType="DELIVERY_PARTNER"
    >
      <DeliveryPartnerDashboard />
    </ProtectedAuthShell>
  );
}

function DeliveryPartnerDashboard() {
  const { user, client, refreshUser } = useAuth();
  const [vehicleType, setVehicleType] = useState(
    user?.delivery_partner_profile?.vehicle_type ?? "",
  );
  const [serviceArea, setServiceArea] = useState(
    user?.delivery_partner_profile?.service_area ?? "",
  );
  const [licenseNumber, setLicenseNumber] = useState(
    user?.delivery_partner_profile?.license_number ?? "",
  );
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user?.delivery_partner_profile) return;
    setVehicleType(user.delivery_partner_profile.vehicle_type);
    setServiceArea(user.delivery_partner_profile.service_area);
    setLicenseNumber(user.delivery_partner_profile.license_number ?? "");
  }, [user]);

  if (!user) return null;

  const partner = user.delivery_partner_profile;
  const approvalTone =
    partner?.approval_status === "APPROVED" ? "success" : "accent";

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setNotice(null);
    setError(null);
    try {
      await client.updateDeliveryProfile({
        vehicle_type: vehicleType,
        service_area: serviceArea,
        license_number: licenseNumber || undefined,
      });
      await refreshUser();
      setNotice("Delivery partner profile updated.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to update partner profile.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-2">
      <Card
        title="Partner Approval Status"
        subtitle={`Account: ${user.email}`}
      >
        <div className="flex items-center gap-2">
          <span className="text-sm text-[#34495E]">Onboarding Status:</span>
          <Badge tone={approvalTone}>
            {partner?.approval_status ?? "UNKNOWN"}
          </Badge>
        </div>
        <p className="mt-3 text-sm leading-relaxed text-[#252B32]">
          {partner?.approval_status === "APPROVED"
            ? "Your partner profile is approved. Optional pickup and return dispatch legs will appear here in Milestone 4."
            : "Your partner application is pending Admin verification. Once approved, you can accept pickup and return legs."}
        </p>
      </Card>

      <Card
        title="Vehicle & Service Area"
        subtitle="Operational details for dispatch matching"
      >
        {notice && (
          <Alert tone="success" className="mb-4">
            {notice}
          </Alert>
        )}
        {error && (
          <Alert tone="error" className="mb-4">
            {error}
          </Alert>
        )}
        <form onSubmit={handleSave} className="space-y-3.5">
          <Input
            label="Vehicle Type"
            value={vehicleType}
            onChange={(e) => setVehicleType(e.target.value)}
            required
          />
          <Input
            label="Service Area"
            value={serviceArea}
            onChange={(e) => setServiceArea(e.target.value)}
            required
          />
          <Input
            label="License Number"
            value={licenseNumber}
            onChange={(e) => setLicenseNumber(e.target.value)}
          />
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? "Saving..." : "Update Partner Profile"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
