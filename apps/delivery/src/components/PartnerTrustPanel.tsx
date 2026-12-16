"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Input,
  LockIcon,
  ShieldCheckIcon,
  StarIcon,
  StatCard,
  useAuth,
} from "@anytime/design-system";
import type {
  AuthSessionSummary,
  ProfileDashboard,
  UserPreferences,
  UserVerificationRecord,
} from "@anytime/shared-types";

export function PartnerTrustPanel() {
  const { user, client } = useAuth();
  const [dashboard, setDashboard] = useState<ProfileDashboard | null>(null);
  const [verifications, setVerifications] = useState<UserVerificationRecord[]>([]);
  const [sessions, setSessions] = useState<AuthSessionSummary[]>([]);
  const [prefs, setPrefs] = useState<UserPreferences | null>(null);

  const [docFile, setDocFile] = useState<File | null>(null);
  const [docNote, setDocNote] = useState("");
  const [kycBusy, setKycBusy] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const [dash, vers, sess, pr] = await Promise.all([
      client.getProfileDashboard().catch(() => null),
      client.getMyVerifications().catch(() => []),
      client.getSessions().catch(() => []),
      client.getPreferences().catch(() => null),
    ]);
    if (dash) setDashboard(dash);
    setVerifications(vers);
    setSessions(sess);
    if (pr) setPrefs(pr);
  }, [client]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleUploadPartnerDoc(e: FormEvent) {
    e.preventDefault();
    if (!docFile) return;
    setKycBusy(true);
    setNotice(null);
    setError(null);
    try {
      const mime = (
        ["image/jpeg", "image/png", "image/webp", "application/pdf"].includes(docFile.type)
          ? docFile.type
          : "image/jpeg"
      ) as "image/jpeg" | "image/png" | "image/webp" | "application/pdf";
      const presigned = await client.presignIdentityDocument({
        document_type: "PARTNER_ID",
        filename: docFile.name,
        mime_type: mime,
        file_size_bytes: docFile.size,
      });
      const putRes = await fetch(presigned.upload_url, {
        method: "PUT",
        headers: presigned.required_headers,
        body: docFile,
      });
      if (!putRes.ok) throw new Error("Storage rejected document upload.");
      await client.submitIdentityVerification(presigned.verification_id, docNote.trim());
      setDocFile(null);
      setDocNote("");
      setNotice("Partner verification document uploaded privately for Trust review.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setKycBusy(false);
    }
  }

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const ack = await client.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setNotice(ack.message);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password change failed.");
    }
  }

  if (!user) return null;

  const partnerStats = dashboard?.partner_stats;

  return (
    <div className="space-y-6">
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? <Alert tone="error">{error}</Alert> : null}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Courier Rating"
          value={partnerStats?.average_rating ? `${partnerStats.average_rating.toFixed(1)} ★` : "New"}
          hint={`${partnerStats?.review_count ?? 0} verified ratings`}
          tone="primary"
          icon={<StarIcon size={16} />}
        />
        <StatCard
          label="Completed Deliveries"
          value={partnerStats?.completed_count ?? 0}
          hint="Verified drops recorded"
          tone="success"
          icon={<ShieldCheckIcon size={16} />}
        />
        <StatCard
          label="Identity Status"
          value={
            dashboard?.verification_statuses.DELIVERY_PARTNER ??
            dashboard?.verification_statuses.IDENTITY ??
            "NOT_STARTED"
          }
          hint="Private KYC review"
          tone="neutral"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card
          title="Partner Identity Verification"
          subtitle="Upload driver ID / permit into private MinIO storage (supports resubmission if requested)."
        >
          <form onSubmit={handleUploadPartnerDoc} className="space-y-3">
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-xs"
            />
            <Input
              label="Notes for Reviewer"
              value={docNote}
              onChange={(e) => setDocNote(e.target.value)}
              placeholder="Optional license / plate clarification"
            />
            <Button type="submit" variant="primary" disabled={kycBusy || !docFile}>
              {kycBusy ? "Uploading…" : "Submit Partner Verification"}
            </Button>
          </form>
          {verifications.length > 0 ? (
            <div className="mt-4 space-y-2 border-t border-[#EAEAEA] pt-3">
              {verifications.map((v) => (
                <div
                  key={v.id}
                  className="flex items-center justify-between rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2 text-xs"
                >
                  <div>
                    <p className="font-semibold text-[#242424]">
                      {v.verification_scope} · {v.document_type ?? "DOC"}
                    </p>
                    {v.rejection_reason ? (
                      <p className="text-[#9B2B21]">{v.rejection_reason}</p>
                    ) : null}
                  </div>
                  <Badge
                    tone={
                      v.status === "APPROVED"
                        ? "success"
                        : v.status === "REJECTED" || v.status === "RESUBMISSION_REQUIRED"
                          ? "danger"
                          : "accent"
                    }
                  >
                    {v.status}
                  </Badge>
                </div>
              ))}
            </div>
          ) : null}
        </Card>

        <Card
          title="Security, Sessions & Chat Alerts"
          subtitle="Keep partner credentials protected and manage active dispatch devices."
        >
          <form onSubmit={handleChangePassword} className="space-y-2.5">
            <Input
              label="Current Password"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
            <Input
              label="New Password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              minLength={8}
              required
            />
            <Button type="submit" variant="outline" size="sm">
              <LockIcon size={14} /> Update Password
            </Button>
          </form>

          {prefs ? (
            <div className="mt-4 space-y-2 border-t border-[#EAEAEA] pt-3 text-xs">
              <label className="flex items-center justify-between">
                <span>Delivery chat alerts</span>
                <input
                  type="checkbox"
                  checked={prefs.notify_chat}
                  onChange={(e) =>
                    void client
                      .updatePreferences({ notify_chat: e.target.checked })
                      .then(setPrefs)
                  }
                />
              </label>
              <label className="flex items-center justify-between">
                <span>Show read receipts in chat</span>
                <input
                  type="checkbox"
                  checked={prefs.show_read_receipts}
                  onChange={(e) =>
                    void client
                      .updatePreferences({ show_read_receipts: e.target.checked })
                      .then(setPrefs)
                  }
                />
              </label>
            </div>
          ) : null}

          <div className="mt-4 space-y-1.5 border-t border-[#EAEAEA] pt-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[#242424]">
                Active Sessions ({sessions.filter((s) => !s.revoked_at).length})
              </span>
              <button
                type="button"
                onClick={() =>
                  void client.revokeOtherSessions().then(() => loadData())
                }
                className="font-semibold text-[#946400] hover:underline"
              >
                Sign out other devices
              </button>
            </div>
            {sessions.slice(0, 4).map((s) => (
              <div key={s.id} className="flex items-center justify-between text-[#737373]">
                <span>
                  {s.masked_ip ?? "—"} {s.is_current ? "(Current)" : ""}
                </span>
                <span>{s.revoked_at ? "Revoked" : "Active"}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
