"use client";

import { useState, type FormEvent } from "react";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { useAuth } from "./AuthContext";

export interface AuthPanelProps {
  appName: string;
  allowRegistration: boolean;
  registrationType?: "STANDARD" | "DELIVERY_PARTNER";
  onSuccess?: () => void;
  titleOverride?: string;
  subtitleOverride?: string;
}

export function AuthPanel({
  appName,
  allowRegistration,
  registrationType = "STANDARD",
  onSuccess,
  titleOverride,
  subtitleOverride,
}: AuthPanelProps) {
  const { error, clearError, login, register, client } = useAuth();

  const [mode, setMode] = useState<"LOGIN" | "REGISTER" | "RESET">("LOGIN");
  const [submitting, setSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [city, setCity] = useState("");
  const [vehicleType, setVehicleType] = useState("");
  const [vehicleDetails, setVehicleDetails] = useState("");
  const [serviceArea, setServiceArea] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [verificationDocRef, setVerificationDocRef] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setLocalError(null);
    setStatusMessage(null);
    clearError();

    try {
      if (mode === "LOGIN") {
        await login({ email, password });
        onSuccess?.();
      } else if (mode === "REGISTER" && allowRegistration) {
        await register({
          email,
          password,
          full_name: fullName,
          city: city || undefined,
          account_type: registrationType,
          vehicle_type:
            registrationType === "DELIVERY_PARTNER" ? vehicleType : undefined,
          vehicle_details:
            registrationType === "DELIVERY_PARTNER"
              ? vehicleDetails || undefined
              : undefined,
          service_area:
            registrationType === "DELIVERY_PARTNER" ? serviceArea : undefined,
          contact_phone:
            registrationType === "DELIVERY_PARTNER"
              ? contactPhone || undefined
              : undefined,
          verification_doc_ref:
            registrationType === "DELIVERY_PARTNER"
              ? verificationDocRef || undefined
              : undefined,
        });
        onSuccess?.();
      } else if (mode === "RESET") {
        if (!resetToken.trim()) {
          const ack = await client.requestPasswordReset(email);
          setStatusMessage(ack.message);
        } else {
          const ack = await client.confirmPasswordReset(resetToken, newPassword);
          setStatusMessage(ack.message);
          setMode("LOGIN");
        }
      }
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Authentication failed.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card
      title={
        titleOverride ??
        (mode === "LOGIN"
          ? `Sign in to ${appName}`
          : mode === "REGISTER"
            ? `Create ${appName} Account`
            : "Reset Password")
      }
      subtitle={
        subtitleOverride ??
        (registrationType === "DELIVERY_PARTNER"
          ? "Manage optional pickup and return transport jobs, live GPS tracking, and handover codes"
          : allowRegistration
            ? "One unified Anytime account works for both Renting and Listing"
            : "Restricted internal portal — sign in with an authorized account")
      }
    >
      <div className="mb-4 flex flex-wrap gap-2">
        <Button
          variant={mode === "LOGIN" ? "primary" : "outline"}
          size="sm"
          onClick={() => {
            setMode("LOGIN");
            setLocalError(null);
            clearError();
          }}
        >
          Sign In
        </Button>
        {allowRegistration && (
          <Button
            variant={mode === "REGISTER" ? "primary" : "outline"}
            size="sm"
            onClick={() => {
              setMode("REGISTER");
              setLocalError(null);
              clearError();
            }}
          >
            Register
          </Button>
        )}
        <Button
          variant={mode === "RESET" ? "primary" : "outline"}
          size="sm"
          onClick={() => {
            setMode("RESET");
            setLocalError(null);
            clearError();
          }}
        >
          Reset Password
        </Button>
      </div>

      {(localError || error) && (
        <Alert tone="error" className="mb-4">
          {localError ?? error}
        </Alert>
      )}
      {statusMessage && (
        <Alert tone="success" className="mb-4">
          {statusMessage}
        </Alert>
      )}

      <form onSubmit={handleSubmit} className="space-y-3.5">
        {mode === "REGISTER" && (
          <Input
            label="Full Name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />
        )}

        <Input
          label="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        {mode !== "RESET" && (
          <Input
            label="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={mode === "REGISTER" ? 8 : 1}
            required
          />
        )}

        {mode === "REGISTER" && (
          <Input
            label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="Optional"
          />
        )}

        {mode === "REGISTER" && registrationType === "DELIVERY_PARTNER" && (
          <>
            <Input
              label="Vehicle Type"
              value={vehicleType}
              onChange={(e) => setVehicleType(e.target.value)}
              placeholder="e.g. Two-Wheeler, Van"
              required
            />
            <Input
              label="Vehicle Details (Optional)"
              value={vehicleDetails}
              onChange={(e) => setVehicleDetails(e.target.value)}
              placeholder="e.g. Honda Activa • KA01AB1234"
            />
            <Input
              label="Service Area"
              value={serviceArea}
              onChange={(e) => setServiceArea(e.target.value)}
              placeholder="e.g. Bengaluru"
              required
            />
            <Input
              label="Contact Phone (Optional)"
              value={contactPhone}
              onChange={(e) => setContactPhone(e.target.value)}
              placeholder="+91..."
            />
            <Input
              label="Verification Doc Ref (Optional)"
              value={verificationDocRef}
              onChange={(e) => setVerificationDocRef(e.target.value)}
              placeholder="DL / ID reference"
            />
          </>
        )}

        {mode === "RESET" && (
          <>
            <Input
              label="Reset Token (if already issued)"
              value={resetToken}
              onChange={(e) => setResetToken(e.target.value)}
              placeholder="Leave blank to request a reset token"
            />
            {resetToken.trim() && (
              <Input
                label="New Password"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                minLength={8}
                required
              />
            )}
          </>
        )}

        <Button
          type="submit"
          variant="primary"
          className="w-full"
          disabled={submitting}
        >
          {submitting
            ? "Submitting..."
            : mode === "LOGIN"
              ? `Continue to ${appName}`
              : mode === "REGISTER"
                ? "Create Account"
                : resetToken.trim()
                  ? "Confirm New Password"
                  : "Request Password Reset"}
        </Button>
      </form>
    </Card>
  );
}
