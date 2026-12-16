"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LockIcon,
  ShieldCheckIcon,
  StatCard,
  useAuth,
} from "@anytime/design-system";
import type {
  AdminObservabilityMetrics,
  ChatMessage,
  ChatReport,
  SecurityEventRecord,
  UserVerificationRecord,
} from "@anytime/shared-types";

export interface AdminTrustSecurityPanelProps {
  mode: "VERIFICATIONS" | "CHAT_REPORTS" | "SECURITY_OBS";
}

export function AdminTrustSecurityPanel({ mode }: AdminTrustSecurityPanelProps) {
  const { client } = useAuth();
  const [verifications, setVerifications] = useState<UserVerificationRecord[]>([]);
  const [chatReports, setChatReports] = useState<ChatReport[]>([]);
  const [securityEvents, setSecurityEvents] = useState<SecurityEventRecord[]>([]);
  const [metrics, setMetrics] = useState<AdminObservabilityMetrics | null>(null);

  const [accessReason, setAccessReason] = useState("");
  const [decisionNotes, setDecisionNotes] = useState<Record<string, string>>({});
  const [signedDocUrls, setSignedDocUrls] = useState<Record<string, string>>({});
  const [transcripts, setTranscripts] = useState<Record<string, ChatMessage[]>>({});

  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadModeData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (mode === "VERIFICATIONS") {
        setVerifications(await client.getAdminVerifications());
      } else if (mode === "CHAT_REPORTS") {
        setChatReports(await client.getAdminChatReports());
      } else {
        const [ev, m] = await Promise.all([
          client.getAdminSecurityEvents(undefined, 80),
          client.getAdminObservabilityMetrics(),
        ]);
        setSecurityEvents(ev);
        setMetrics(m);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Access restricted or failed to load.");
    } finally {
      setLoading(false);
    }
  }, [client, mode]);

  useEffect(() => {
    void loadModeData();
  }, [loadModeData]);

  if (loading) {
    return (
      <Card>
        <p className="text-sm text-[#737373]">Loading Trust & Security console…</p>
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? <Alert tone="error">{error}</Alert> : null}

      {mode === "VERIFICATIONS" && (
        <div className="space-y-4">
          <Card
            title="Identity & Partner Verifications"
            subtitle="Document URLs remain short-lived (private MinIO) and require a logged justification (>= 8 chars)."
          >
            <Input
              label="Mandatory Investigation Justification (Logged to Security Audit)"
              value={accessReason}
              onChange={(e) => setAccessReason(e.target.value)}
              placeholder="e.g. Reviewing submitted driving license for identity approval"
            />
          </Card>

          {verifications.length === 0 ? (
            <EmptyState
              icon={<ShieldCheckIcon size={20} />}
              title="No Verification Requests"
              description="Identity and contact verifications will appear here."
            />
          ) : (
            <div className="space-y-3">
              {verifications.map((v) => (
                <Card key={v.id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-[#242424]">
                        {v.verification_scope} · {v.document_type ?? "CONTACT"}
                      </p>
                      <p className="text-xs text-[#737373]">
                        User ID: {v.user_id} · Updated{" "}
                        {new Date(v.updated_at).toLocaleString()}
                      </p>
                      {v.submitted_note ? (
                        <p className="mt-1 text-xs text-[#242424]">
                          Note: {v.submitted_note}
                        </p>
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

                  {v.has_document && (
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={accessReason.trim().length < 8}
                        onClick={() =>
                          void client
                            .getAdminVerificationDocumentUrl(v.id, accessReason.trim())
                            .then((res) => {
                              setSignedDocUrls((prev) => ({
                                ...prev,
                                [v.id]: res.download_url,
                              }));
                              setNotice("Short-lived KYC document link generated & audited.");
                            })
                            .catch((e) =>
                              setError(e instanceof Error ? e.message : "Failed to inspect doc."),
                            )
                        }
                      >
                        <LockIcon size={13} /> View Private Document
                      </Button>
                      {signedDocUrls[v.id] ? (
                        <a
                          href={signedDocUrls[v.id]}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs font-semibold text-[#946400] underline"
                        >
                          Open Signed Document
                        </a>
                      ) : null}
                    </div>
                  )}

                  {v.verification_scope !== "EMAIL" && v.verification_scope !== "PHONE" && (
                    <div className="mt-3 flex flex-wrap items-end gap-2 border-t border-[#EAEAEA] pt-3">
                      <div className="min-w-[200px] flex-1">
                        <Input
                          label="Rejection / Review Note"
                          value={decisionNotes[v.id] ?? ""}
                          onChange={(e) =>
                            setDecisionNotes((prev) => ({ ...prev, [v.id]: e.target.value }))
                          }
                          placeholder="Reason if rejecting or asking for clearer scan"
                        />
                      </div>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() =>
                          void client
                            .decideAdminVerification(v.id, { status: "APPROVED" })
                            .then(() => {
                              setNotice("Verification approved.");
                              return loadModeData();
                            })
                            .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
                        }
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          void client
                            .decideAdminVerification(v.id, {
                              status: "RESUBMISSION_REQUIRED",
                              rejection_reason:
                                decisionNotes[v.id]?.trim() || "Please re-upload clearer document",
                            })
                            .then(() => {
                              setNotice("Requested resubmission.");
                              return loadModeData();
                            })
                            .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
                        }
                      >
                        Request Resubmission
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() =>
                          void client
                            .decideAdminVerification(v.id, {
                              status: "REJECTED",
                              rejection_reason:
                                decisionNotes[v.id]?.trim() || "Document verification failed",
                            })
                            .then(() => {
                              setNotice("Verification rejected.");
                              return loadModeData();
                            })
                            .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
                        }
                      >
                        Reject
                      </Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {mode === "CHAT_REPORTS" && (
        <div className="space-y-4">
          <Card
            title="Delivery Chat Reports & Private Transcript Review"
            subtitle="Private chat transcripts are restricted to Trust Moderators & Security Auditors and logged with reason."
          >
            <Input
              label="Transcript Access Reason (>= 8 chars)"
              value={accessReason}
              onChange={(e) => setAccessReason(e.target.value)}
              placeholder="e.g. Reviewing escalated harassment report in delivery thread"
            />
          </Card>

          {chatReports.length === 0 ? (
            <EmptyState
              icon={<ShieldCheckIcon size={20} />}
              title="No Chat Abuse Reports"
              description="Reported delivery job conversations appear here."
            />
          ) : (
            <div className="space-y-3">
              {chatReports.map((r) => (
                <Card key={r.id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-[#242424]">
                        Rental {r.rental_code} · Reason: {r.reason}
                      </p>
                      <p className="text-xs text-[#737373]">
                        Job ID: {r.delivery_job_id} · Block requested:{" "}
                        {r.block_chat ? "YES" : "NO"}
                      </p>
                      {r.details ? <p className="mt-1 text-xs">{r.details}</p> : null}
                    </div>
                    <Badge tone={r.status === "OPEN" ? "danger" : "success"}>{r.status}</Badge>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={accessReason.trim().length < 8}
                      onClick={() =>
                        void client
                          .getAdminChatTranscript(r.id, accessReason.trim())
                          .then((msgs) =>
                            setTranscripts((prev) => ({ ...prev, [r.id]: msgs })),
                          )
                          .catch((e) => setError(e instanceof Error ? e.message : "Blocked"))
                      }
                    >
                      <LockIcon size={13} /> Inspect Transcript
                    </Button>
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() =>
                        void client
                          .moderateAdminChatReport(r.id, {
                            status: "ACTION_TAKEN",
                            resolution_notes: "Conversation closed by Trust Moderator",
                            close_conversation: true,
                          })
                          .then(() => {
                            setNotice("Report moderated and thread closed.");
                            return loadModeData();
                          })
                          .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
                      }
                    >
                      Close Conversation
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() =>
                        void client
                          .moderateAdminChatReport(r.id, { status: "DISMISSED" })
                          .then(() => loadModeData())
                      }
                    >
                      Dismiss
                    </Button>
                  </div>

                  {transcripts[r.id] ? (
                    <div className="mt-3 max-h-52 space-y-1.5 overflow-y-auto rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs">
                      {transcripts[r.id].map((m) => (
                        <div key={m.id}>
                          <strong>
                            {m.sender_name} ({m.sender_role}):
                          </strong>{" "}
                          {m.body}
                        </div>
                      ))}
                    </div>
                  ) : null}
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {mode === "SECURITY_OBS" && (
        <div className="space-y-5">
          {metrics && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="HTTP p50 / p95 / p99"
                value={`${metrics.http.p50_ms} / ${metrics.http.p95_ms} / ${metrics.http.p99_ms} ms`}
                hint={`${metrics.http.requests_total} requests · ${metrics.http.rate_limit_hits} rate-limited`}
                tone="primary"
              />
              <StatCard
                label="PostgreSQL Pool"
                value={`${metrics.database.pool.checked_out ?? 0} / ${metrics.database.pool.size ?? 0}`}
                hint={`Health: ${metrics.database.health}`}
                tone="success"
              />
              <StatCard
                label="Redis Pub/Sub"
                value={metrics.redis.status}
                hint={
                  metrics.redis.latency_ms != null
                    ? `Ping: ${metrics.redis.latency_ms} ms`
                    : "Fallback memory active"
                }
                tone="neutral"
              />
              <StatCard
                label="Live WebSockets"
                value={metrics.websocket.active_connections}
                hint={`${metrics.websocket.messages_delivered_total} WS frames delivered`}
                tone="neutral"
              />
            </div>
          )}

          <Card
            title="Data Retention & Security Hygiene"
            subtitle="Purge expired notifications, redacted completed chat messages, and expired KYC objects."
          >
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                void client
                  .runAdminRetentionPurge()
                  .then((res) =>
                    setNotice(
                      `Retention purge complete: ${res.expired_notifications_deleted} notifications, ${res.expired_chat_messages_redacted} chat msgs, ${res.expired_kyc_objects_purged} KYC docs.`,
                    ),
                  )
                  .catch((e) => setError(e instanceof Error ? e.message : "Retention failed"))
              }
            >
              Run Retention Purge Now
            </Button>
          </Card>

          <Card title="Redacted Security Audit Trail">
            {securityEvents.length === 0 ? (
              <p className="text-xs text-[#737373]">No security events recorded yet.</p>
            ) : (
              <div className="max-h-96 space-y-2 overflow-y-auto text-xs">
                {securityEvents.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2"
                  >
                    <div>
                      <span className="font-bold text-[#242424]">{ev.event_type}</span>
                      <span className="ml-2 text-[#737373]">
                        IP: {ev.masked_ip ?? "—"} · Req: {ev.request_id ?? "—"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge
                        tone={
                          ev.severity === "HIGH" || ev.severity === "CRITICAL"
                            ? "danger"
                            : ev.severity === "WARN"
                              ? "accent"
                              : "neutral"
                        }
                      >
                        {ev.severity}
                      </Badge>
                      <span className="text-[#737373]">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
