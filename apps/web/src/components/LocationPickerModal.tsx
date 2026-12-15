"use client";

import { useState } from "react";
import {
  Alert,
  Button,
  LocationSearchInput,
  MapPinIcon,
  Modal,
} from "@anytime/design-system";
import type { PreferredLocation } from "../lib/locationPreference";

export interface LocationPickerModalProps {
  open: boolean;
  onClose: () => void;
  currentLocation: PreferredLocation | null;
  onSelect: (loc: PreferredLocation | null) => void;
}

export function LocationPickerModal({
  open,
  onClose,
  currentLocation,
  onSelect,
}: LocationPickerModalProps) {
  const [geoLoading, setGeoLoading] = useState(false);
  const [geoError, setGeoError] = useState<string | null>(null);

  function handleUseGps() {
    setGeoError(null);
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGeoError(
        "Browser location is unavailable here. Search your neighborhood or city below.",
      );
      return;
    }
    setGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGeoLoading(false);
        onSelect({
          label: "Current GPS Location",
          latitude: Number(pos.coords.latitude.toFixed(6)),
          longitude: Number(pos.coords.longitude.toFixed(6)),
          source: "gps",
        });
        onClose();
      },
      (err) => {
        setGeoLoading(false);
        setGeoError(
          err.code === err.PERMISSION_DENIED
            ? "Location permission denied. Search any neighborhood or city manually below."
            : "Could not detect current coordinates. Try searching an address below.",
        );
      },
      { enableHighAccuracy: false, timeout: 9000 },
    );
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Choose Your Discovery Location"
      subtitle="See rentals near you using OpenStreetMap Nominatim search or browser GPS"
      maxWidth="md"
    >
      <div className="space-y-4">
        {currentLocation && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3 text-xs">
            <div>
              <p className="font-semibold text-[#242424]">
                Active: {currentLocation.label}
              </p>
              <p className="text-[#737373]">
                {currentLocation.source === "manual"
                  ? "Manually selected (prioritized over GPS)"
                  : "From browser GPS permission"}{" "}
                • {currentLocation.latitude.toFixed(4)},{" "}
                {currentLocation.longitude.toFixed(4)}
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                onSelect(null);
                onClose();
              }}
            >
              Clear Location
            </Button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            disabled={geoLoading}
            onClick={handleUseGps}
          >
            <MapPinIcon size={15} />
            {geoLoading
              ? "Detecting GPS Location..."
              : "Use My Browser Location"}
          </Button>
          <span className="text-xs text-[#737373]">
            GPS is only requested with your explicit permission.
          </span>
        </div>

        {geoError && <Alert tone="error">{geoError}</Alert>}

        <LocationSearchInput
          label="Search Neighborhood, City, or Area (OSM Nominatim)"
          placeholder="e.g. Indiranagar, Bengaluru or Bandra, Mumbai"
          onSelectLocation={(match) => {
            onSelect({
              label: match.display_name,
              city: match.city ?? undefined,
              latitude: match.latitude,
              longitude: match.longitude,
              source: "manual",
            });
            onClose();
          }}
        />
      </div>
    </Modal>
  );
}
