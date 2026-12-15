"use client";

import { useState, type KeyboardEvent } from "react";
import type { GeocodeResult } from "@anytime/shared-types";
import { useAuth } from "../auth/AuthContext";
import { Button } from "./Button";
import { Input } from "./Input";

export interface LocationSearchInputProps {
  label?: string;
  cityHint?: string;
  placeholder?: string;
  onSelectLocation: (result: GeocodeResult) => void;
}

export function LocationSearchInput({
  label = "Search Address (Nominatim)",
  cityHint,
  placeholder = "e.g. 12th Main Road Indiranagar Bengaluru",
  onSelectLocation,
}: LocationSearchInputProps) {
  const { client } = useAuth();
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<GeocodeResult[]>([]);
  const [attribution, setAttribution] = useState(
    "© OpenStreetMap contributors",
  );
  const [error, setError] = useState<string | null>(null);
  const [emptyNotice, setEmptyNotice] = useState<string | null>(null);

  async function runDeliberateSearch() {
    const trimmed = query.trim();
    if (trimmed.length < 3) {
      setError("Enter at least 3 characters and press Search.");
      return;
    }
    setSearching(true);
    setError(null);
    setEmptyNotice(null);
    try {
      const res = await client.geocodeAddress(trimmed, cityHint, 5);
      setAttribution(res.attribution);
      setResults(res.results);
      if (res.results.length === 0) {
        setEmptyNotice(
          "No matches found. Enter the address manually and click on the map.",
        );
      }
    } catch (err) {
      setResults([]);
      setError(
        err instanceof Error
          ? err.message
          : "Geocoding unavailable; enter address manually and place pin on map.",
      );
    } finally {
      setSearching(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      event.stopPropagation();
      void runDeliberateSearch();
    }
  }

  return (
    <div className="space-y-2 rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3">
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-[220px] flex-1">
          <Input
            label={label}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
          />
        </div>
        <Button
          type="button"
          variant="secondary"
          disabled={searching}
          onClick={() => void runDeliberateSearch()}
        >
          {searching ? "Searching..." : "Find Address"}
        </Button>
      </div>
      <p className="text-[11px] text-[#5C6873]">
        Deliberate search only (no autocomplete) • {attribution}
      </p>
      {error && (
        <p className="text-xs font-medium text-[#B9382C]" role="alert">
          {error}
        </p>
      )}
      {emptyNotice && (
        <p className="text-xs text-[#34495E]">{emptyNotice}</p>
      )}
      {results.length > 0 && (
        <div className="space-y-1.5">
          {results.map((match, idx) => (
            <button
              key={`${match.latitude}-${match.longitude}-${idx}`}
              type="button"
              onClick={() => {
                onSelectLocation(match);
                setResults([]);
              }}
              className="block w-full rounded border border-[#DCE1E5] bg-white px-3 py-2 text-left text-xs text-[#252B32] transition-colors hover:border-[#172B40] hover:bg-[#F2F4F5]"
            >
              <p className="font-medium text-[#172B40]">{match.display_name}</p>
              <p className="mt-0.5 text-[11px] text-[#5C6873]">
                {match.latitude.toFixed(5)}, {match.longitude.toFixed(5)}
              </p>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
