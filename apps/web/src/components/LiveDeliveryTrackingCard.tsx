"use client";

import { useEffect, useState } from "react";
import {
  Alert,
  AnytimeMap,
  Badge,
  Button,
  useAuth,
  type AnytimeMapMarker,
} from "@anytime/design-system";
import type {
  DeliveryJob,
  DeliveryTrackingState,
} from "@anytime/shared-types";

export interface LiveDeliveryTrackingCardProps {
  job: DeliveryJob;
  tileUrl?: string;
  attribution?: string;
}

const ACTIVE_WS_STATUSES = new Set([
  "ACCEPTED",
  "PARTNER_TO_PICKUP",
  "ITEM_COLLECTED",
  "IN_TRANSIT",
]);

function formatAge(isoTimestamp: string, nowMs: number): string {
  const sec = Math.max(0, Math.round((nowMs - new Date(isoTimestamp).getTime()) / 1000));
  if (sec < 60) return `${sec}s ago`;
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}m ago`;
  return `${Math.floor(min / 60)}h ago`;
}

export function LiveDeliveryTrackingCard({
  job,
  tileUrl,
  attribution,
}: LiveDeliveryTrackingCardProps) {
  const { client } = useAuth();
  const [tracking, setTracking] = useState<DeliveryTrackingState | null>(null);
  const [wsState, setWsState] = useState<
    "CONNECTING" | "LIVE" | "CLOSED" | "STOPPED"
  >("CONNECTING");
  const [error, setError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const shouldTrack = ACTIVE_WS_STATUSES.has(job.status);

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 5000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    let active = true;
    let ws: WebSocket | null = null;

    void client
      .getDeliveryJobTracking(job.id)
      .then((snapshot) => {
        if (active) setTracking(snapshot);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load tracking state.",
          );
        }
      });

    if (!shouldTrack) {
      setWsState("STOPPED");
      return () => {
        active = false;
      };
    }

    const wsUrl = client.getDeliveryTrackingWebSocketUrl(job.id);
    if (!wsUrl) {
      setWsState("CLOSED");
      return () => {
        active = false;
      };
    }

    setWsState("CONNECTING");
    ws = new WebSocket(wsUrl);
    ws.onopen = () => {
      if (active) setWsState("LIVE");
    };
    ws.onmessage = (event) => {
      if (!active) return;
      try {
        const msg = JSON.parse(String(event.data)) as {
          type?: string;
          tracking?: DeliveryTrackingState;
        };
        if (msg.tracking) {
          setTracking(msg.tracking);
        }
        if (msg.type === "tracking_stopped") {
          setWsState("STOPPED");
          setTracking((prev) =>
            prev
              ? {
                  ...prev,
                  tracking_active: false,
                  tracking_allowed: false,
                  partner_location: null,
                }
              : prev,
          );
        }
      } catch {
        // Ignore malformed non-JSON frames safely.
      }
    };
    ws.onerror = () => {
      if (active) setWsState("CLOSED");
    };
    ws.onclose = () => {
      if (active) {
        setWsState((prev) => (prev === "STOPPED" ? "STOPPED" : "CLOSED"));
      }
    };

    return () => {
      active = false;
      if (ws && ws.readyState < WebSocket.CLOSING) {
        ws.close();
      }
    };
  }, [client, job.id, job.status, shouldTrack]);

  if (!tracking && !error) {
    return (
      <p className="mt-2 text-xs text-[#737373]">
        Loading live delivery tracking map...
      </p>
    );
  }

  const originPoint =
    tracking?.origin ??
    (job.origin_latitude != null && job.origin_longitude != null
      ? {
          latitude: job.origin_latitude,
          longitude: job.origin_longitude,
          label: job.origin_address ?? job.origin_neighborhood ?? job.city,
        }
      : null);

  const destPoint =
    tracking?.destination ??
    (job.destination_latitude != null && job.destination_longitude != null
      ? {
          latitude: job.destination_latitude,
          longitude: job.destination_longitude,
          label:
            job.destination_address ?? job.destination_neighborhood ?? job.city,
        }
      : null);

  const partnerLoc = tracking?.partner_location ?? null;
  const staleAfterSec = tracking?.stale_after_seconds ?? 90;
  const ageSeconds = partnerLoc
    ? (nowMs - new Date(partnerLoc.received_at).getTime()) / 1000
    : 0;
  const isStale = Boolean(
    tracking?.is_stale || (partnerLoc && ageSeconds > staleAfterSec),
  );

  const markers: AnytimeMapMarker[] = [];
  if (originPoint) {
    markers.push({
      id: `${job.id}-origin`,
      latitude: originPoint.latitude,
      longitude: originPoint.longitude,
      title: "Pickup Point",
      subtitle: originPoint.label ?? undefined,
      badge: "ORIGIN",
      color: "#242424",
    });
  }
  if (destPoint) {
    markers.push({
      id: `${job.id}-dest`,
      latitude: destPoint.latitude,
      longitude: destPoint.longitude,
      title: "Destination",
      subtitle: destPoint.label ?? undefined,
      badge: "DESTINATION",
      color: "#D99B00",
    });
  }
  if (partnerLoc) {
    markers.push({
      id: `${job.id}-partner`,
      latitude: partnerLoc.latitude,
      longitude: partnerLoc.longitude,
      title: isStale
        ? "Courier Last Known Location (Stale)"
        : "Delivery Partner (Live)",
      subtitle: `Updated ${formatAge(partnerLoc.received_at, nowMs)}${
        partnerLoc.accuracy_meters
          ? ` • ±${Math.round(partnerLoc.accuracy_meters)}m`
          : ""
      }`,
      badge: isStale ? "STALE" : "LIVE GPS",
      color: isStale ? "#737373" : "#166534",
    });
  }

  return (
    <div className="mt-3 space-y-3 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wider text-[#242424]">
          Live Delivery Tracking ({job.leg_type})
        </p>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={wsState === "LIVE" ? "success" : "neutral"}>
            WS: {wsState}
          </Badge>
          {partnerLoc ? (
            <Badge tone={isStale ? "accent" : "success"}>
              {isStale ? "Last Known Location (Stale)" : "Live GPS Active"}
            </Badge>
          ) : (
            <Badge tone="neutral">
              {tracking?.tracking_allowed
                ? "Awaiting Partner GPS"
                : "Tracking Inactive / Stopped"}
            </Badge>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              void client.getDeliveryJobTracking(job.id).then(setTracking)
            }
          >
            Refresh GPS
          </Button>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {isStale && partnerLoc && (
        <Alert tone="info">
          Location updates have paused. Showing the last known courier position
          from {formatAge(partnerLoc.received_at, nowMs)} (stale after{" "}
          {staleAfterSec}s).
        </Alert>
      )}

      <AnytimeMap
        tileUrl={tileUrl}
        attribution={tracking?.map_attribution ?? attribution}
        markers={markers}
        routeLine={tracking?.route_estimate?.geometry ?? null}
        heightClassName="h-[260px] sm:h-[320px]"
      />

      <div className="grid gap-2 text-xs text-[#242424] sm:grid-cols-2">
        <p>
          <strong>Route Distance:</strong>{" "}
          {tracking?.route_estimate?.distance_label ??
            (job.estimated_distance_km != null
              ? `Approx. ${job.estimated_distance_km} km straight-line (Haversine; no road ETA)`
              : "Coordinates unavailable")}
        </p>
        <p>
          <strong>Latest Telemetry:</strong>{" "}
          {partnerLoc
            ? `${partnerLoc.latitude.toFixed(5)}, ${partnerLoc.longitude.toFixed(5)} (${formatAge(
                partnerLoc.received_at,
                nowMs,
              )})`
            : tracking?.stopped_at
              ? `Tracking ended at ${new Date(tracking.stopped_at).toLocaleTimeString()}`
              : "No active courier coordinates reported"}
        </p>
      </div>
    </div>
  );
}
