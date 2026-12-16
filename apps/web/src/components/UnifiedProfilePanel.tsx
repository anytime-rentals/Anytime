"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LockIcon,
  ShieldCheckIcon,
  StarIcon,
  StatCard,
  UploadCloudIcon,
  UserIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  AuthSessionSummary,
  ProfileDashboard,
  UserPreferences,
  UserVerificationRecord,
  VerificationStatus,
} from "@anytime/shared-types";

type ProfileSection =
  | "OVERVIEW"
  | "VERIFICATION"
  | "SECURITY"
  | "PREFERENCES"
  | "DATA";

function statusTone(status: VerificationStatus | undefined) {
  switch (status) {
    case "APPROVED":
      return "success" as const;
    case "PENDING":
    case "UNDER_REVIEW":
      return "accent" as const;
    case "REJECTED":
    case "RESUBMISSION_REQUIRED":
      return "danger" as const;
    default:
      return "neutral" as const;
  }
}

export function UnifiedProfilePanel() {
  const { user, client, updateProfile } = useAuth();

  const [section, setSection] = useState<ProfileSection>("OVERVIEW");
  const [dashboard, setDashboard] = useState<ProfileDashboard | null>(null);
  const [verifications, setVerifications] = useState<UserVerificationRecord[]>([]);
  const [sessions, setSessions] = useState<AuthSessionSummary[]>([]);
  const [prefs, setPrefs] = useState<UserPreferences | null>(null);

  const [fullName, setFullName] = useState(user?.profile.full_name ?? "");
  const [city, setCity] = useState(user?.profile.city ?? "");
  const [neighborhood, setNeighborhood] = useState(user?.profile.neighborhood ?? "");
  const [bio, setBio] = useState(user?.profile.bio ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");

  const [avatarBusy, setAvatarBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Contact OTP verification
  const [contactCodeInputs, setContactCodeInputs] = useState<{
    EMAIL: string;
    PHONE: string;
  }>({ EMAIL: "", PHONE: "" });
  const [devCodeHints, setDevCodeHints] = useState<{
    EMAIL?: string | null;
    PHONE?: string | null;
  }>({});

  // Identity KYC upload
  const [docType, setDocType] = useState<
    "PASSPORT" | "DRIVING_LICENSE" | "NATIONAL_ID" | "PARTNER_ID"
  >("DRIVING_LICENSE");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docNote, setDocNote] = useState("");
  const [kycBusy, setKycBusy] = useState(false);

  // Security & password
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  // Data export & deletion
  const [exportJson, setExportJson] = useState<string | null>(null);
  const [deletionReason, setDeletionReason] = useState("");

  const loadTrustState = useCallback(async () => {
    try {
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
    } catch {
      // ignore partial failure
    }
  }, [client]);

  useEffect(() => {
    void loadTrustState();
  }, [loadTrustState]);

  useEffect(() => {
    if (!user) return;
    setFullName(user.profile.full_name);
    setCity(user.profile.city ?? "");
    setNeighborhood(user.profile.neighborhood ?? "");
    setBio(user.profile.bio ?? "");
    setPhone(user.phone ?? "");
  }, [user]);

  if (!user) return null;

  const avatarSrc = user.profile.avatar_thumb_url
    ? client.resolveMediaUrl(user.profile.avatar_thumb_url)
    : user.profile.avatar_url
      ? client.resolveMediaUrl(user.profile.avatar_url)
      : null;

  async function handleSaveProfile(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setNotice(null);
    setError(null);
    try {
      await updateProfile({
        full_name: fullName.trim(),
        city: city.trim() || undefined,
        neighborhood: neighborhood.trim() || undefined,
        bio: bio.trim() || undefined,
        phone: phone.trim() || undefined,
      });
      setNotice("Unified Owner + Renter profile updated.");
      await loadTrustState();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleAvatarUpload(file: File | null) {
    if (!file) return;
    setAvatarBusy(true);
    setNotice(null);
    setError(null);
    try {
      await client.uploadAvatar(file);
      await updateProfile({});
      setNotice("Profile photo verified and uploaded to private storage.");
      await loadTrustState();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload avatar.");
    } finally {
      setAvatarBusy(false);
    }
  }

  async function handleRequestContact(scope: "EMAIL" | "PHONE") {
    setNotice(null);
    setError(null);
    try {
      const ack = await client.requestContactVerification(scope);
      setDevCodeHints((prev) => ({ ...prev, [scope]: ack.dev_code }));
      setNotice(ack.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to start ${scope} verification.`);
    }
  }

  async function handleConfirmContact(scope: "EMAIL" | "PHONE") {
    const code = contactCodeInputs[scope].trim();
    if (!code) return;
    setNotice(null);
    setError(null);
    try {
      await client.confirmContactVerification(scope, code);
      setContactCodeInputs((prev) => ({ ...prev, [scope]: "" }));
      setDevCodeHints((prev) => ({ ...prev, [scope]: null }));
      await updateProfile({});
      await loadTrustState();
      setNotice(`${scope} verification confirmed.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification code rejected.");
    }
  }

  async function handleUploadIdentity(event: FormEvent) {
    event.preventDefault();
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
        document_type: docType,
        filename: docFile.name,
        mime_type: mime,
        file_size_bytes: docFile.size,
      });
      const putRes = await fetch(presigned.upload_url, {
        method: "PUT",
        headers: presigned.required_headers,
        body: docFile,
      });
      if (!putRes.ok) {
        throw new Error("Private storage rejected document upload.");
      }
      await client.submitIdentityVerification(presigned.verification_id, docNote.trim());
      setDocFile(null);
      setDocNote("");
      setNotice("Verification document uploaded privately and queued for Trust review.");
      await loadTrustState();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Identity verification upload failed.");
    } finally {
      setKycBusy(false);
    }
  }

  async function handleChangePassword(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const ack = await client.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setNotice(ack.message);
      await loadTrustState();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password.");
    }
  }

  async function handleTogglePreference(key: keyof UserPreferences, next: boolean) {
    if (!prefs) return;
    setError(null);
    try {
      const updated = await client.updatePreferences({ [key]: next });
      setPrefs(updated);
      setNotice("Preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preference.");
    }
  }

  async function handleExportData() {
    setNotice(null);
    setError(null);
    try {
      const exp = await client.requestDataExport();
      setExportJson(JSON.stringify(exp.bundle, null, 2));
      setNotice("Personal data export generated cleanly.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate export.");
    }
  }

  async function handleRequestDeletion(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    setError(null);
    try {
      const res = await client.requestAccountDeletion(deletionReason);
      setDeletionReason("");
      setNotice(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit deletion request.");
    }
  }

  const sectionTabs: Array<{ key: ProfileSection; label: string }> = [
    { key: "OVERVIEW", label: "Profile & Reputation" },
    { key: "VERIFICATION", label: "Verifications" },
    { key: "SECURITY", label: "Sessions & Password" },
    { key: "PREFERENCES", label: "Notifications & Privacy" },
    { key: "DATA", label: "Data & Deletion" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#EAEAEA] bg-white p-4">
        <div className="flex items-center gap-3.5">
          <div className="relative h-14 w-14 overflow-hidden rounded-full border-2 border-[#F5C542] bg-[#FFF9E8]">
            {avatarSrc ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={avatarSrc}
                alt={user.profile.full_name}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-[#7A5500]">
                <UserIcon size={24} />
              </div>
            )}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-extrabold text-[#242424]">
                {user.profile.full_name}
              </h2>
              <Badge tone="accent">{user.roles.join(" + ")}</Badge>
              <Badge
                tone={
                  dashboard?.verification_statuses.IDENTITY === "APPROVED"
                    ? "success"
                    : "neutral"
                }
              >
                ID: {dashboard?.verification_statuses.IDENTITY ?? "NOT_STARTED"}
              </Badge>
            </div>
            <p className="text-xs text-[#737373]">
              Unified Owner + Renter account · Member since{" "}
              {new Date(user.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/users/${user.id}`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2 text-xs font-semibold text-[#242424] hover:border-[#E9AD16]"
          >
            <ShieldCheckIcon size={14} className="text-[#D99B00]" />
            View Public Profile
          </Link>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {sectionTabs.map((t) => (
          <Button
            key={t.key}
            size="sm"
            variant={section === t.key ? "primary" : "outline"}
            onClick={() => setSection(t.key)}
          >
            {t.label}
          </Button>
        ))}
      </div>

      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      {section === "OVERVIEW" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <Card
              title="Personal Details & Photo"
              subtitle="Only display name, photo, bio, neighborhood, ratings and verification badges appear publicly."
            >
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3">
                <div>
                  <p className="text-xs font-semibold text-[#242424]">Profile Photo</p>
                  <p className="text-[11px] text-[#737373]">
                    JPEG, PNG or WEBP up to 5MB. Verified via Pillow before storage.
                  </p>
                </div>
                <label className="cursor-pointer rounded-xl border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-semibold text-[#242424] hover:border-[#D99B00]">
                  <span className="inline-flex items-center gap-1.5">
                    <UploadCloudIcon size={14} />
                    {avatarBusy ? "Uploading…" : "Upload Avatar"}
                  </span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    disabled={avatarBusy}
                    onChange={(e) => void handleAvatarUpload(e.target.files?.[0] ?? null)}
                  />
                </label>
              </div>

              <form onSubmit={handleSaveProfile} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Input
                    label="Full Name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                  <Input
                    label="Private Phone (Never Public)"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91 98..."
                  />
                  <Input
                    label="City"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                  />
                  <Input
                    label="Neighborhood"
                    value={neighborhood}
                    onChange={(e) => setNeighborhood(e.target.value)}
                  />
                </div>
                <Input
                  label="Public Bio"
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder="Share how you care for rented gear"
                />
                <div className="flex justify-end">
                  <Button type="submit" variant="primary" disabled={saving}>
                    {saving ? "Saving…" : "Save Unified Profile"}
                  </Button>
                </div>
              </form>
            </Card>
          </div>

          <div className="space-y-4 lg:col-span-5">
            <div className="grid gap-3 sm:grid-cols-2">
              <StatCard
                label="Owner Reputation"
                value={
                  dashboard?.owner_stats.average_rating
                    ? `${dashboard.owner_stats.average_rating.toFixed(1)} ★`
                    : "New"
                }
                hint={`${dashboard?.owner_stats.completed_count ?? 0} completed · ${dashboard?.owner_stats.active_listings_count ?? 0} active listings`}
                tone="primary"
                icon={<StarIcon size={16} />}
              />
              <StatCard
                label="Renter Reputation"
                value={
                  dashboard?.renter_stats.average_rating
                    ? `${dashboard.renter_stats.average_rating.toFixed(1)} ★`
                    : "New"
                }
                hint={`${dashboard?.renter_stats.completed_count ?? 0} completed · ${dashboard?.renter_stats.review_count ?? 0} reviews`}
                tone="success"
                icon={<CheckIcon size={16} />}
              />
            </div>

            <Card title="Membership & Account Summary">
              <div className="space-y-2 text-xs text-[#242424]">
                <p>
                  <span className="text-[#737373]">Private Email:</span> {user.email}
                </p>
                <p>
                  <span className="text-[#737373]">Active Plans:</span>{" "}
                  {dashboard?.membership_labels?.length
                    ? dashboard.membership_labels.join(" · ")
                    : "Default Free Tiers"}
                </p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  <Badge tone={user.email_verified ? "success" : "neutral"}>
                    Email: {user.email_verified ? "Verified" : "Unverified"}
                  </Badge>
                  <Badge tone={user.phone_verified ? "success" : "neutral"}>
                    Phone: {user.phone_verified ? "Verified" : "Unverified"}
                  </Badge>
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}

      {section === "VERIFICATION" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Email & Phone Verification"
            subtitle="OTP verification is strictly used for account contact security."
          >
            <div className="space-y-4">
              {(["EMAIL", "PHONE"] as const).map((scope) => {
                const isVerified =
                  scope === "EMAIL" ? Boolean(user.email_verified) : Boolean(user.phone_verified);
                return (
                  <div
                    key={scope}
                    className="space-y-2.5 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5"
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-bold text-[#242424]">{scope} Verification</p>
                      <Badge tone={isVerified ? "success" : "neutral"}>
                        {isVerified ? "APPROVED" : "PENDING"}
                      </Badge>
                    </div>
                    {!isVerified && (
                      <>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleRequestContact(scope)}
                          >
                            Send 6-Digit Code
                          </Button>
                          {devCodeHints[scope] ? (
                            <span className="self-center text-xs font-semibold text-[#7A5500]">
                              Dev code: {devCodeHints[scope]}
                            </span>
                          ) : null}
                        </div>
                        <div className="flex gap-2">
                          <div className="flex-1">
                            <Input
                              label={`${scope} OTP`}
                              value={contactCodeInputs[scope]}
                              onChange={(e) =>
                                setContactCodeInputs((prev) => ({
                                  ...prev,
                                  [scope]: e.target.value,
                                }))
                              }
                              placeholder="6 digits"
                              maxLength={6}
                            />
                          </div>
                          <div className="flex items-end">
                            <Button
                              size="sm"
                              variant="primary"
                              onClick={() => void handleConfirmContact(scope)}
                            >
                              Verify
                            </Button>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          </Card>

          <Card
            title="Identity Verification (Private KYC Storage)"
            subtitle="Documents stay in private MinIO storage accessible only to Trust Moderators with a logged reason."
          >
            <form onSubmit={handleUploadIdentity} className="space-y-3">
              <div>
                <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                  Document Type
                </label>
                <select
                  value={docType}
                  onChange={(e) =>
                    setDocType(
                      e.target.value as
                        | "PASSPORT"
                        | "DRIVING_LICENSE"
                        | "NATIONAL_ID"
                        | "PARTNER_ID",
                    )
                  }
                  className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
                >
                  <option value="DRIVING_LICENSE">Driving License</option>
                  <option value="NATIONAL_ID">National ID</option>
                  <option value="PASSPORT">Passport</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-[#737373]">
                  Select Document (JPEG / PNG / WEBP / PDF, max 5MB)
                </label>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp,application/pdf"
                  onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded-xl border border-[#EAEAEA] bg-white px-3 py-2 text-xs text-[#242424]"
                />
              </div>
              <Input
                label="Submission Note (Optional)"
                value={docNote}
                onChange={(e) => setDocNote(e.target.value)}
                placeholder="Any clarification for Trust Reviewer"
              />
              <Button type="submit" variant="primary" disabled={kycBusy || !docFile}>
                {kycBusy ? "Uploading Privately…" : "Submit Verification Document"}
              </Button>
            </form>

            <div className="mt-4 space-y-2 border-t border-[#EAEAEA] pt-3">
              <p className="text-xs font-semibold text-[#242424]">Submission History</p>
              {verifications.length === 0 ? (
                <p className="text-xs text-[#737373]">No verification submissions yet.</p>
              ) : (
                verifications.map((v) => (
                  <div
                    key={v.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-[#242424]">
                        {v.verification_scope} · {v.document_type ?? "CONTACT"}
                      </p>
                      {v.rejection_reason ? (
                        <p className="text-[#9B2B21]">Reason: {v.rejection_reason}</p>
                      ) : null}
                    </div>
                    <Badge tone={statusTone(v.status)}>{v.status}</Badge>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      )}

      {section === "SECURITY" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <Card
              title="Change Password"
              subtitle="Updating your password immediately revokes all other active sessions."
            >
              <form onSubmit={handleChangePassword} className="space-y-3">
                <Input
                  label="Current Password"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
                <Input
                  label="New Password (Min 8 chars)"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  minLength={8}
                  required
                />
                <Button type="submit" variant="primary">
                  <LockIcon size={14} /> Update Password
                </Button>
              </form>
            </Card>
          </div>

          <div className="lg:col-span-7">
            <Card
              title="Active & Recent Sessions"
              headerExtra={
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void client
                      .revokeOtherSessions()
                      .then((ack) => {
                        setNotice(ack.message);
                        return loadTrustState();
                      })
                      .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
                  }
                >
                  Logout Other Devices
                </Button>
              }
            >
              {sessions.length === 0 ? (
                <EmptyState title="No Sessions Listed" description="Session details appear here." />
              ) : (
                <div className="space-y-2">
                  {sessions.map((s) => (
                    <div
                      key={s.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2.5 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-[#242424]">
                          {s.user_agent ? s.user_agent.slice(0, 52) : "Web Client"}
                        </p>
                        <p className="text-[#737373]">
                          IP: {s.masked_ip ?? "—"} · Role: {s.active_role} · Expires{" "}
                          {new Date(s.expires_at).toLocaleDateString()}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {s.is_current ? <Badge tone="success">Current</Badge> : null}
                        {s.revoked_at ? (
                          <Badge tone="neutral">Revoked</Badge>
                        ) : (
                          !s.is_current && (
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() =>
                                void client
                                  .revokeSession(s.id)
                                  .then(() => loadTrustState())
                              }
                            >
                              Revoke
                            </Button>
                          )
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}

      {section === "PREFERENCES" && (
        <Card
          title="Notification & Privacy Controls"
          subtitle="Control what alerts you receive and whether read receipts are broadcast in delivery chat."
        >
          {!prefs ? (
            <p className="text-xs text-[#737373]">Loading preferences…</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {(
                [
                  ["notify_rentals", "Rental requests & status updates"],
                  ["notify_negotiations", "Counter-offers & negotiation activity"],
                  ["notify_chat", "Delivery partner chat alerts"],
                  ["notify_delivery", "Delivery assignments & live status changes"],
                  ["notify_reviews", "Post-rental review reminders"],
                  ["notify_verifications", "Identity / contact verification decisions"],
                  ["notify_disputes", "Dispute replies & resolution updates"],
                  ["show_read_receipts", "Send read receipts in delivery chat"],
                  ["quiet_mode_enabled", "Quiet mode (suppress non-critical alerts)"],
                ] as Array<[keyof UserPreferences, string]>
              ).map(([key, label]) => (
                <label
                  key={key}
                  className="flex items-center justify-between gap-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2.5 text-xs text-[#242424]"
                >
                  <span className="font-medium">{label}</span>
                  <input
                    type="checkbox"
                    checked={prefs[key]}
                    onChange={(e) => void handleTogglePreference(key, e.target.checked)}
                    className="h-4 w-4 accent-[#D99B00]"
                  />
                </label>
              ))}
            </div>
          )}
        </Card>
      )}

      {section === "DATA" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Personal Data Export"
            subtitle="Generate a sanitized JSON bundle of your profile, items, rentals, and preferences."
          >
            <Button variant="primary" onClick={() => void handleExportData()}>
              Generate My Data Export
            </Button>
            {exportJson ? (
              <pre className="mt-3 max-h-64 overflow-auto rounded-xl border border-[#EAEAEA] bg-[#FAFAFA] p-3 text-[11px] text-[#242424]">
                {exportJson}
              </pre>
            ) : null}
          </Card>

          <Card
            title="Account Deletion Request"
            subtitle="Audited deletion request. Completed rentals & disputes remain preserved per compliance rules."
          >
            <form onSubmit={handleRequestDeletion} className="space-y-3">
              <Input
                label="Reason for leaving"
                value={deletionReason}
                onChange={(e) => setDeletionReason(e.target.value)}
                required
                minLength={3}
              />
              <Button type="submit" variant="danger">
                Submit Deletion Request
              </Button>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}

function CheckIcon({ size = 16 }: { size?: number }) {
  return <ShieldCheckIcon size={size} />;
}
