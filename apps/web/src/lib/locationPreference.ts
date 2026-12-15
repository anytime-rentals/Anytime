export interface PreferredLocation {
  label: string;
  city?: string;
  latitude: number;
  longitude: number;
  source: "manual" | "gps";
}

export type DiscoveryViewMode = "SPLIT" | "MAP" | "LIST";

const LOCATION_STORAGE_KEY = "anytime_preferred_location_v1";
const VIEW_STORAGE_KEY = "anytime_discovery_view_v1";

export function loadPreferredLocation(): PreferredLocation | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(LOCATION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PreferredLocation>;
    if (
      typeof parsed.latitude === "number" &&
      Number.isFinite(parsed.latitude) &&
      typeof parsed.longitude === "number" &&
      Number.isFinite(parsed.longitude) &&
      typeof parsed.label === "string"
    ) {
      return {
        label: parsed.label,
        city: parsed.city,
        latitude: parsed.latitude,
        longitude: parsed.longitude,
        source: parsed.source === "manual" ? "manual" : "gps",
      };
    }
    return null;
  } catch {
    return null;
  }
}

export function savePreferredLocation(loc: PreferredLocation | null): void {
  if (typeof window === "undefined") return;
  try {
    if (!loc) {
      window.localStorage.removeItem(LOCATION_STORAGE_KEY);
    } else {
      window.localStorage.setItem(LOCATION_STORAGE_KEY, JSON.stringify(loc));
    }
  } catch {
    // Ignore storage quota errors safely.
  }
}

export function loadDiscoveryViewMode(): DiscoveryViewMode {
  if (typeof window === "undefined") return "SPLIT";
  try {
    const saved = window.localStorage.getItem(VIEW_STORAGE_KEY);
    if (saved === "SPLIT" || saved === "MAP" || saved === "LIST") {
      return saved;
    }
  } catch {
    // Ignore storage read errors safely.
  }
  return "SPLIT";
}

export function saveDiscoveryViewMode(mode: DiscoveryViewMode): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(VIEW_STORAGE_KEY, mode);
  } catch {
    // Ignore storage write errors safely.
  }
}
