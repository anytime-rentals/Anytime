"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "./Alert";
import { Badge, type BadgeTone } from "./Badge";
import { Button } from "./Button";
import { Input } from "./Input";

export interface HandoverVerificationCardProps {
  handoverTypeLabel: string;
  referenceLabel: string;
  viewerRole: "RECEIVER" | "GIVER";
  recipientPartyLabel: string;
  verifierPartyLabel: string;
  status?: string | null;
  expiresAt?: string | null;
  attemptCount?: number;
  maxAttempts?: number;
  verifiedAt?: string | null;
  generatedCode?: string | null;
  loading?: boolean;
  error?: string | null;
  notice?: string | null;
  onGenerate?: () => void;
  onVerify?: (code: string) => void;
  onRefreshStatus?: () => void;
}

function formatCountdown(remainingSeconds: number): string {
  const safe = Math.max(0, remainingSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function statusTone(status: string | null | undefined): BadgeTone {
  if (status === "VERIFIED") return "success";
  if (status === "PENDING") return "accent";
  return "neutral";
}

export function HandoverVerificationCard({
  handoverTypeLabel,
  referenceLabel,
  viewerRole,
  recipientPartyLabel,
  verifierPartyLabel,
  status,
  expiresAt,
  attemptCount = 0,
  maxAttempts = 5,
  verifiedAt,
  generatedCode,
  loading = false,
  error,
  notice,
  onGenerate,
  onVerify,
  onRefreshStatus,
}: HandoverVerificationCardProps) {
  const [codeInput, setCodeInput] = useState("");
  const [secondsLeft, setSecondsLeft] = useState<number>(0);

  useEffect(() => {
    if (!expiresAt || status !== "PENDING") {
      setSecondsLeft(0);
      return;
    }
    const compute = () => {
      const diff = Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000);
      setSecondsLeft(Math.max(0, diff));
    };
    compute();
    const timer = setInterval(compute, 1000);
    return () => clearInterval(timer);
  }, [expiresAt, status]);

  const isExpired =
    status === "EXPIRED" || (status === "PENDING" && !!expiresAt && secondsLeft <= 0);
  const isLocked = status === "LOCKED" || attemptCount >= maxAttempts;
  const effectiveStatus = isExpired && status === "PENDING" ? "EXPIRED" : status;
  const attemptsRemaining = Math.max(0, maxAttempts - attemptCount);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!onVerify || !codeInput.trim()) return;
    onVerify(codeInput.trim());
    setCodeInput("");
  }

  return (
    <div className="rounded-2xl border border-[#EAEAEA] bg-white p-4 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
            In-App Handover Code
          </p>
          <p className="text-sm font-bold text-[#242424]">
            {handoverTypeLabel} • {referenceLabel}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={statusTone(effectiveStatus)}>
            {effectiveStatus ?? "NOT_GENERATED"}
          </Badge>
          {onRefreshStatus && (
            <Button
              variant="outline"
              disabled={loading}
              onClick={onRefreshStatus}
            >
              Refresh Status
            </Button>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-3">
          <Alert tone="error">{error}</Alert>
        </div>
      )}
      {notice && (
        <div className="mt-3">
          <Alert tone="success">{notice}</Alert>
        </div>
      )}

      {effectiveStatus === "VERIFIED" ? (
        <div className="mt-3 rounded-xl border border-[#BBF7D0] bg-[#EAF7EE] p-3 text-xs text-[#166534]">
          Handover verified
          {verifiedAt ? ` at ${new Date(verifiedAt).toLocaleString()}` : ""}. Code
          is invalidated and cannot be reused.
        </div>
      ) : viewerRole === "RECEIVER" ? (
        <div className="mt-3 space-y-3">
          <p className="text-xs text-[#737373]">
            As the receiving party ({recipientPartyLabel}), show this temporary 6-digit
            In-App Handover Code to the {verifierPartyLabel} when the physical handover
            happens. Only {verifierPartyLabel} verifies it in their app.
          </p>

          {generatedCode && effectiveStatus === "PENDING" && !isExpired ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E9AD16] bg-[#FFF9E8] p-3.5 shadow-xs">
              <div>
                <p className="text-xs text-[#737373]">Your 6-Digit Handover Code</p>
                <p className="mt-1 inline-block rounded-xl border border-[#E9AD16]/60 bg-white px-3.5 py-1.5 font-mono text-2xl font-extrabold tracking-[0.35em] text-[#242424] shadow-xs">
                  {generatedCode}
                </p>
              </div>
              <div className="text-right text-xs text-[#737373]">
                <p>
                  Expires in{" "}
                  <span className="font-semibold text-[#242424]">
                    {formatCountdown(secondsLeft)}
                  </span>
                </p>
                <p className="mt-0.5 text-[#737373]">
                  Attempts used: {attemptCount}/{maxAttempts}
                </p>
              </div>
            </div>
          ) : effectiveStatus === "PENDING" && !isExpired ? (
            <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#242424]">
              An active code exists until{" "}
              {expiresAt ? new Date(expiresAt).toLocaleTimeString() : "expiry"} (expires
              in {formatCountdown(secondsLeft)}). For security, plain codes are never stored
              or re-fetched; generate a fresh code if you refreshed the page.
            </div>
          ) : (
            <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs text-[#737373]">
              {isExpired
                ? "Previous handover code expired. Generate a fresh 6-digit code."
                : isLocked
                  ? "Maximum verification attempts reached. Generate a fresh 6-digit code."
                  : "Generate a fresh 6-digit In-App Handover Code to display at handover."}
            </div>
          )}

          {onGenerate && (
            <Button
              variant="accent"
              disabled={loading}
              onClick={onGenerate}
            >
              {loading
                ? "Generating..."
                : effectiveStatus === "PENDING" && !isExpired
                  ? "Generate Fresh Code"
                  : "Generate In-App Handover Code"}
            </Button>
          )}
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          <p className="text-xs text-[#737373]">
            As the handing-over party ({verifierPartyLabel}), inspect the 6-digit In-App
            Handover Code displayed inside the {recipientPartyLabel}&apos;s app and enter
            it below to confirm handover.
          </p>

          {!effectiveStatus ? (
            <p className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2 text-xs text-[#737373]">
              Awaiting {recipientPartyLabel} to generate the In-App Handover Code in their
              app. Click Refresh Status once they have generated it.
            </p>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-2 text-xs text-[#242424]">
              <span>
                {isExpired
                  ? "Code expired — ask recipient to generate a fresh code."
                  : isLocked
                    ? "Code locked (5 attempts used) — ask recipient to generate a fresh code."
                    : `Code active • Expires in ${formatCountdown(secondsLeft)}`}
              </span>
              <span>Attempts remaining: {attemptsRemaining}/{maxAttempts}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-3">
            <Input
              label={`Enter 6-Digit Code from ${recipientPartyLabel}`}
              value={codeInput}
              onChange={(e) => setCodeInput(e.target.value)}
              placeholder="6-digit code"
              maxLength={6}
              inputMode="numeric"
              pattern="\d{6}"
              required
            />
            <Button
              type="submit"
              variant="primary"
              disabled={
                loading ||
                codeInput.trim().length !== 6 ||
                effectiveStatus !== "PENDING" ||
                isExpired ||
                isLocked
              }
            >
              {loading ? "Verifying..." : "Verify Handover"}
            </Button>
          </form>
        </div>
      )}
    </div>
  );
}
