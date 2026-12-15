"use client";

import { useEffect, useRef, useState } from "react";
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
  MapRuntimeConfig,
  PartnerLocationUpdateRequest,
} from "@anytime/shared-types";

export interface PartnerLiveGpsCardProps {
  job: DeliveryJob;
  mapConfig: MapRuntimeConfig | null;
}

const ACTIVE_GPS_STATUSES = new Set([
  "PARTNER_TO_PICKUP",
  "ITEM_COLLECTED",
  "IN_TRANSIT",
]);

function haversineMeters(
  lat1: number,
  lng1: number,
  lat2: number,
  lng2: number,
): number {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLng = (lng2 - lng1) * rad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return 6371000 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

export function PartnerLiveGpsCard({
  job,
  mapConfig,
}: PartnerLiveGpsCardProps) {
  const { client } = useAuth();
  const isTrackingJob = ACTIVE_GPS_STATUSES.has(job.status);

  const [gpsEnabled, setGpsEnabled] = useState(isTrackingJob);
  const [wsState, setWsState] = useState<
    "IDLE" | "CONNECTING" | "CONNECTED" | "DISCONNECTED" | "STOPPED"
  >("IDLE");
  const [gpsStatus, setGpsStatus] = useState<string>("Idle");
  const [gpsError, setGpsError] = useState<string | null>(null);
  const [currentGps, setCurrentGps] = useState<{
    latitude: number;
    longitude: number;
    accuracy?: number;
    recordedAt: string;
  } | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const lastSentRef = useRef<{
    latitude: number;
    longitude: number;
    sentAtMs: number;
  } | null>(null);

  const minIntervalSec = mapConfig?.tracking_min_interval_seconds ?? 5;
  const minDistanceM = mapConfig?.tracking_min_distance_meters ?? 10;

  useEffect(() => {
    setGpsEnabled(isTrackingJob);
    if (!isTrackingJob) {
      setWsState("STOPPED");
      setGpsStatus("Tracking stopped (job not in active pickup/transit).");
      setCurrentGps(null);
      lastSentRef.current = null;
    }
  }, [isTrackingJob]);

  useEffect(() => {
    if (!isTrackingJob || !gpsEnabled) {
      return;
    }

    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsError(
        "Browser Geolocation API is unavailable in this device/browser.",
      );
      setGpsStatus("Geolocation Unavailable");
      return;
    }

    let cancelled = false;
    setGpsError(null);
    setGpsStatus("Requesting browser GPS permission...");

    const wsUrl = client.getDeliveryTrackingWebSocketUrl(job.id);
    if (wsUrl) {
      setWsState("CONNECTING");
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onopen = () => {
        if (!cancelled) setWsState("CONNECTED");
      };
      ws.onmessage = (event) => {
        if (cancelled) return;
        try {
          const msg = JSON.parse(String(event.data)) as {
            type?: string;
            message?: string;
          };
          if (msg.type === "tracking_stopped") {
            setWsState("STOPPED");
            setGpsEnabled(false);
          } else if (msg.type === "error" && msg.message) {
            setGpsError(msg.message);
          }
        } catch {
          // Ignore malformed WS payloads.
        }
      };
      ws.onerror = () => {
        if (!cancelled) setWsState("DISCONNECTED");
      };
      ws.onclose = () => {
        if (!cancelled) {
          setWsState((prev) => (prev === "STOPPED" ? "STOPPED" : "DISCONNECTED"));
        }
      };
    }

    const watchId = navigator.geolocation.watchPosition(
      (position) => {
        if (cancelled) return;
        const latitude = Number(position.coords.latitude.toFixed(6));
        const longitude = Number(position.coords.longitude.toFixed(6));
        const accuracy = Number.isFinite(position.coords.accuracy)
          ? Math.round(position.coords.accuracy)
          : undefined;
        const recordedAt = new Date(
          position.timestamp || Date.now(),
        ).toISOString();

        setGpsError(null);
        setGpsStatus("GPS Active");
        setCurrentGps({ latitude, longitude, accuracy, recordedAt });

        const nowMs = Date.now();
        const prev = lastSentRef.current;
        if (prev) {
          const elapsedSec = (nowMs - prev.sentAtMs) / 1000;
          const movedM = haversineMeters(
            prev.latitude,
            prev.longitude,
            latitude,
            longitude,
          );
          if (elapsedSec < minIntervalSec && movedM < minDistanceM) {
            return;
          }
        }

        lastSentRef.current = { latitude, longitude, sentAtMs: nowMs };
        const payload: PartnerLocationUpdateRequest = {
          latitude,
          longitude,
          accuracy_meters: accuracy,
          recorded_at: recordedAt,
        };

        const ws = wsRef.current;
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "location_update", ...payload }));
        } else {
          void client.sendDeliveryJobLocation(job.id, payload).catch((err) => {
            if (!cancelled) {
              setGpsError(
                err instanceof Error
                  ? err.message
                  : "Failed to publish location update.",
              );
            }
          });
        }
      },
      (geoErr) => {
        if (cancelled) return;
        if (geoErr.code === geoErr.PERMISSION_DENIED) {
          setGpsError(
            "GPS permission denied. Enable browser location permission to stream live updates.",
          );
          setGpsStatus("Permission Denied");
        } else if (geoErr.code === geoErr.TIMEOUT) {
          setGpsError("GPS signal timed out while reading browser location.");
          setGpsStatus("GPS Timeout");
        } else {
          setGpsError("Unable to obtain GPS fix from browser geolocation.");
          setGpsStatus("GPS Unavailable");
        }
      },
      {
        enableHighAccuracy: true,
        maximumAge: 5000,
        timeout: 15000,
      },
    );

    return () => {
      cancelled = true;
      navigator.geolocation.clearWatch(watchId);
      if (wsRef.current && wsRef.current.readyState < WebSocket.CLOSING) {
        wsRef.current.close();
      }
      wsRef.current = null;
    };
  }, [client, gpsEnabled, isTrackingJob, job.id, minDistanceM, minIntervalSec]);

  if (!isTrackingJob && job.origin_latitude == null) {
    return null;
  }

  const markers: AnytimeMapMarker[] = [];
  if (job.origin_latitude != null && job.origin_longitude != null) {
    markers.push({
      id: `${job.id}-orig`,
      latitude: job.origin_latitude,
      longitude: job.origin_longitude,
      title: "Pickup Point",
      subtitle: job.origin_address ?? job.origin_neighborhood ?? job.city,
      badge: "PICKUP",
      color: "#172B40",
    });
  }
  if (job.destination_latitude != null && job.destination_longitude != null) {
    markers.push({
      id: `${job.id}-dest`,
      latitude: job.destination_latitude,
      longitude: job.destination_longitude,
      title: "Destination",
      subtitle:
        job.destination_address ?? job.destination_neighborhood ?? job.city,
      badge: "DROPOFF",
      color: "#D99A36",
    });
  }

  const routeLine: Array<[number, number]> | null =
    job.origin_latitude != null &&
    job.origin_longitude != null &&
    job.destination_latitude != null &&
    job.destination_longitude != null
      ? [
          [job.origin_longitude, job.origin_latitude],
          [job.destination_longitude, job.destination_latitude],
        ]
      : null;

  return (
    <div className="mt-4 space-y-3 rounded-xl border border-[#DCE1E5] bg-[#F8FAFB] p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wider text-[#172B40]">
          Assigned Route & Live Partner GPS
        </p>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={wsState === "CONNECTED" ? "success" : "neutral"}>
            WS: {wsState}
          </Badge>
          <Badge tone={currentGps ? "success" : "neutral"}>{gpsStatus}</Badge>
          {isTrackingJob && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setGpsEnabled((prev) => !prev)}
            >
              {gpsEnabled ? "Pause GPS Share" : "Resume Live GPS"}
            </Button>
          )}
        </div>
      </div>

      {gpsError && <Alert tone="error">{gpsError}</Alert>}

      <AnytimeMap
        tileUrl={mapConfig?.map_tile_url}
        attribution={mapConfig?.map_attribution}
        markers={markers}
        userLocation={
          currentGps
            ? {
                latitude: currentGps.latitude,
                longitude: currentGps.longitude,
                label: "Your Live Partner GPS",
              }
            : null
        }
        routeLine={routeLine}
        heightClassName="h-[240px] sm:h-[300px]"
      />

      <p className="text-xs text-[#34495E]">
        {job.estimated_distance_km != null
          ? `Approx. ${job.estimated_distance_km} km straight-line (Haversine; road ETA not claimed).`
          : "Approximate straight-line view."}
        {currentGps
          ? ` • Your GPS: ${currentGps.latitude.toFixed(5)}, ${currentGps.longitude.toFixed(5)}${
              currentGps.accuracy ? ` (±${currentGps.accuracy}m)` : ""
            }`
          : ""}
      </p>
    </div>
  );
}
