"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useMemo, useRef, useState } from "react";

export interface AnytimeMapMarker {
  id: string;
  latitude: number;
  longitude: number;
  title: string;
  subtitle?: string;
  badge?: string;
  color?: string;
  onSelect?: (markerId: string) => void;
}

export interface AnytimeMapProps {
  tileUrl?: string;
  attribution?: string;
  center?: { latitude: number; longitude: number };
  zoom?: number;
  markers?: AnytimeMapMarker[];
  userLocation?: { latitude: number; longitude: number; label?: string } | null;
  selectedPin?: { latitude: number; longitude: number; label?: string } | null;
  routeLine?: Array<[number, number]> | null;
  onSelectLocation?: (coords: { latitude: number; longitude: number }) => void;
  heightClassName?: string;
}

const DEFAULT_CENTER = { latitude: 12.9716, longitude: 77.5946 };

export function AnytimeMap({
  tileUrl,
  attribution = "© OpenStreetMap contributors",
  center,
  zoom = 12,
  markers = [],
  userLocation = null,
  selectedPin = null,
  routeLine = null,
  onSelectLocation,
  heightClassName = "h-[340px] sm:h-[420px]",
}: AnytimeMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<import("maplibre-gl").Map | null>(null);
  const mlRef = useRef<typeof import("maplibre-gl") | null>(null);
  const markerRefs = useRef<import("maplibre-gl").Marker[]>([]);
  const onSelectRef = useRef(onSelectLocation);
  onSelectRef.current = onSelectLocation;

  const [mapReady, setMapReady] = useState(false);
  const [mapMountedCount, setMapMountedCount] = useState(0);
  const [mapError, setMapError] = useState<string | null>(null);

  const resolvedTileUrl = useMemo(
    () =>
      tileUrl ||
      process.env.NEXT_PUBLIC_MAP_TILE_URL ||
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    [tileUrl],
  );

  const resolvedCenter = useMemo(() => {
    if (center) return center;
    if (selectedPin) {
      return { latitude: selectedPin.latitude, longitude: selectedPin.longitude };
    }
    if (markers.length > 0) {
      return { latitude: markers[0].latitude, longitude: markers[0].longitude };
    }
    if (userLocation) {
      return { latitude: userLocation.latitude, longitude: userLocation.longitude };
    }
    return DEFAULT_CENTER;
  }, [center, markers, selectedPin, userLocation]);

  // Initialize MapLibre GL instance cleanly on client mount only.
  useEffect(() => {
    let cancelled = false;
    const container = containerRef.current;
    if (!container) return;

    void (async () => {
      try {
        const maplibreModule = await import("maplibre-gl");
        if (cancelled || !containerRef.current) return;
        const maplibregl =
          (
            maplibreModule as unknown as {
              default?: typeof import("maplibre-gl");
            }
          ).default ?? maplibreModule;
        mlRef.current = maplibregl;

        if (typeof maplibregl.setWorkerUrl === "function") {
          maplibregl.setWorkerUrl("/maplibre-gl-worker.js");
        }

        const map = new maplibregl.Map({
          container: containerRef.current,
          style: {
            version: 8,
            sources: {
              "osm-raster-tiles": {
                type: "raster",
                tiles: [resolvedTileUrl],
                tileSize: 256,
                attribution,
                maxzoom: 19,
              },
            },
            layers: [
              {
                id: "osm-tiles-layer",
                type: "raster",
                source: "osm-raster-tiles",
                minzoom: 0,
                maxzoom: 19,
              },
            ],
          },
          center: [resolvedCenter.longitude, resolvedCenter.latitude],
          zoom,
          minZoom: 3,
          maxZoom: 18,
          collectResourceTiming: false,
          attributionControl: false,
        });

        map.addControl(
          new maplibregl.NavigationControl({ showCompass: false }),
          "top-right",
        );
        map.addControl(
          new maplibregl.AttributionControl({ compact: true }),
          "bottom-right",
        );

        map.on("load", () => {
          if (!cancelled) setMapReady(true);
        });
        map.on("click", (evt: import("maplibre-gl").MapMouseEvent) => {
          if (onSelectRef.current) {
            onSelectRef.current({
              latitude: Number(evt.lngLat.lat.toFixed(6)),
              longitude: Number(evt.lngLat.lng.toFixed(6)),
            });
          }
        });
        map.on("error", () => {
          // Non-fatal tile/network hiccup leaves map interactive.
        });

        mapRef.current = map;
        setMapMountedCount((c) => c + 1);
      } catch (err) {
        if (!cancelled) {
          setMapError(
            err instanceof Error
              ? err.message
              : "Interactive map could not initialize in this browser.",
          );
        }
      }
    })();

    const resizeObserver =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(() => {
            mapRef.current?.resize();
          })
        : null;
    if (resizeObserver) {
      resizeObserver.observe(container);
    }

    return () => {
      cancelled = true;
      resizeObserver?.disconnect();
      for (const m of markerRefs.current) m.remove();
      markerRefs.current = [];
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
      setMapReady(false);
    };
    // Re-init only when tile provider URL changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resolvedTileUrl, attribution]);

  // Synchronize markers, popups, selected pin, user location & straight-line route.
  useEffect(() => {
    const map = mapRef.current;
    const maplibregl = mlRef.current;
    if (!map || !maplibregl) return;

    for (const old of markerRefs.current) old.remove();
    markerRefs.current = [];

    const bounds = new maplibregl.LngLatBounds();
    let pointCount = 0;

    for (const item of markers) {
      const popupRoot = document.createElement("div");
      popupRoot.className = "min-w-[170px] space-y-1.5 text-xs text-[#242424]";

      if (item.badge) {
        const badgeEl = document.createElement("span");
        badgeEl.className =
          "inline-block rounded-full bg-[#FFF1BD] px-2 py-0.5 text-[10px] font-semibold text-[#7A5500]";
        badgeEl.textContent = item.badge;
        popupRoot.appendChild(badgeEl);
      }

      const titleEl = document.createElement("p");
      titleEl.className = "font-bold text-[#242424]";
      titleEl.textContent = item.title;
      popupRoot.appendChild(titleEl);

      if (item.subtitle) {
        const subEl = document.createElement("p");
        subEl.className = "text-[#737373]";
        subEl.textContent = item.subtitle;
        popupRoot.appendChild(subEl);
      }

      if (item.onSelect) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className =
          "mt-1 rounded-lg bg-[#F5C542] px-2.5 py-1 text-[11px] font-semibold text-[#242424] hover:bg-[#E9AD16]";
        btn.textContent = "Inspect Listing";
        btn.onclick = () => item.onSelect?.(item.id);
        popupRoot.appendChild(btn);
      }

      const popup = new maplibregl.Popup({ offset: 18 }).setDOMContent(popupRoot);
      const marker = new maplibregl.Marker({ color: item.color ?? "#242424" })
        .setLngLat([item.longitude, item.latitude])
        .setPopup(popup)
        .addTo(map);
      markerRefs.current.push(marker);
      bounds.extend([item.longitude, item.latitude]);
      pointCount += 1;
    }

    if (userLocation) {
      const userPopup = new maplibregl.Popup({ offset: 16 }).setText(
        userLocation.label ?? "Your Location",
      );
      const userMarker = new maplibregl.Marker({ color: "#166534" })
        .setLngLat([userLocation.longitude, userLocation.latitude])
        .setPopup(userPopup)
        .addTo(map);
      markerRefs.current.push(userMarker);
      bounds.extend([userLocation.longitude, userLocation.latitude]);
      pointCount += 1;
    }

    if (selectedPin) {
      const pinPopup = new maplibregl.Popup({ offset: 16 }).setText(
        selectedPin.label ?? "Selected Location",
      );
      const pinMarker = new maplibregl.Marker({ color: "#D99B00" })
        .setLngLat([selectedPin.longitude, selectedPin.latitude])
        .setPopup(pinPopup)
        .addTo(map);
      markerRefs.current.push(pinMarker);
      bounds.extend([selectedPin.longitude, selectedPin.latitude]);
      pointCount += 1;
    }

    if (mapReady) {
      const sourceId = "anytime-approx-route";
      const layerId = "anytime-approx-route-line";
      const existingLayer = map.getLayer(layerId);
      const existingSource = map.getSource(sourceId);

      if (routeLine && routeLine.length >= 2) {
        const geojson: GeoJSON.Feature<GeoJSON.LineString> = {
          type: "Feature",
          properties: {},
          geometry: {
            type: "LineString",
            coordinates: routeLine,
          },
        };
        if (existingSource && "setData" in existingSource) {
          (
            existingSource as import("maplibre-gl").GeoJSONSource
          ).setData(geojson);
        } else {
          map.addSource(sourceId, { type: "geojson", data: geojson });
          map.addLayer({
            id: layerId,
            type: "line",
            source: sourceId,
            paint: {
              "line-color": "#D99B00",
              "line-width": 2.5,
              "line-dasharray": [2, 2],
            },
          });
        }
        for (const coord of routeLine) {
          bounds.extend(coord);
          pointCount += 1;
        }
      } else if (existingLayer) {
        map.removeLayer(layerId);
        if (existingSource) map.removeSource(sourceId);
      }
    }

    if (pointCount >= 2 && !bounds.isEmpty()) {
      map.fitBounds(bounds, { padding: 48, maxZoom: 15, duration: 400 });
    } else if (pointCount === 1) {
      const target =
        selectedPin ??
        userLocation ??
        (markers[0]
          ? { latitude: markers[0].latitude, longitude: markers[0].longitude }
          : resolvedCenter);
      map.easeTo({
        center: [target.longitude, target.latitude],
        zoom: Math.max(zoom, 13),
        duration: 300,
      });
    }
  }, [
    mapMountedCount,
    mapReady,
    markers,
    resolvedCenter,
    routeLine,
    selectedPin,
    userLocation,
    zoom,
  ]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const rafId = requestAnimationFrame(() => {
      map.resize();
    });
    return () => cancelAnimationFrame(rafId);
  }, [heightClassName]);

  if (mapError) {
    return (
      <div className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-xs text-[#737373]">
        <p className="font-semibold text-[#242424]">
          Map Display Fallback Active
        </p>
        <p className="mt-1">{mapError}</p>
        <p className="mt-1 text-[11px] text-[#737373]">{attribution}</p>
      </div>
    );
  }

  return (
    <div className="relative overflow-hidden rounded-2xl border border-[#EAEAEA] bg-white shadow-card">
      <div
        ref={containerRef}
        className={`relative w-full overflow-hidden ${heightClassName} ${
          onSelectLocation ? "cursor-crosshair" : ""
        }`}
        aria-label="OpenStreetMap interactive map"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#EAEAEA] bg-[#FFF9E8] px-3.5 py-2 text-[11px] text-[#737373]">
        <span>
          {onSelectLocation
            ? "Click anywhere on the map to move the location pin."
            : "MapLibre GL JS • OpenStreetMap raster tiles"}
        </span>
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
          className="font-semibold text-[#242424] underline"
        >
          {attribution}
        </a>
      </div>
    </div>
  );
}
