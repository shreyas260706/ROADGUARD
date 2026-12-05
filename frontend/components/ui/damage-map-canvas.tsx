"use client";

import { useEffect, useRef } from "react";
import "leaflet/dist/leaflet.css";
import type { InspectionRecord } from "@/lib/roadguard-api";

interface DamageMapCanvasProps {
  records: InspectionRecord[];
  dark?: boolean;
  onSelect: (id: number) => void;
}

const MARKER_COLORS: Record<string, string> = {
  Good: "#16a34a",
  Moderate: "#d97706",
  Poor: "#dc2626",
};

export default function DamageMapCanvas({ records, dark = false, onSelect }: DamageMapCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const onSelectRef = useRef(onSelect);

  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  useEffect(() => {
    let cancelled = false;
    let mapInstance: import("leaflet").Map | null = null;

    async function initMap() {
      const container = containerRef.current;
      if (!container) return;

      const L = await import("leaflet");
      if (cancelled || !containerRef.current) return;

      const valid = records.filter((r) => r.latitude !== null && r.longitude !== null);
      const avgLat = valid.length ? valid.reduce((s, r) => s + Number(r.latitude), 0) / valid.length : 28.7041;
      const avgLon = valid.length ? valid.reduce((s, r) => s + Number(r.longitude), 0) / valid.length : 77.1025;

      mapInstance = L.map(containerRef.current, {
        center: [avgLat, avgLon],
        zoom: valid.length > 0 ? 11 : 10,
        zoomControl: true,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(mapInstance);

      valid.forEach((rec) => {
        if (!mapInstance) return;
        const lat = Number(rec.latitude);
        const lon = Number(rec.longitude);
        const color = MARKER_COLORS[rec.condition_label] ?? "#2563eb";
        const marker = L.circleMarker([lat, lon], {
          radius: 10,
          fillColor: color,
          color: "#ffffff",
          weight: 2.5,
          opacity: 1,
          fillOpacity: 0.92,
        }).addTo(mapInstance);

        marker.bindTooltip(`${rec.inspection_code} · ${rec.condition_label} (${rec.condition_score.toFixed(1)})`, {
          direction: "top",
          offset: [0, -8],
        });

        marker.bindPopup(
          `<div style="font-family:sans-serif;font-size:12px;line-height:1.45;min-width:190px">
            <strong>${rec.inspection_code}</strong><br/>
            <span>${rec.location_label || "Field Inspection Site"}</span><br/>
            <b>${rec.condition_label}</b> (${rec.condition_score.toFixed(1)}/100) · ${rec.total_detections} defects<br/>
            <span style="color:#64748b">${lat.toFixed(5)}, ${lon.toFixed(5)} [${rec.gps_source.toUpperCase()}]</span>
          </div>`,
        );

        marker.on("click", () => {
          onSelectRef.current(rec.id);
        });
      });

      if (valid.length > 1) {
        const bounds = L.latLngBounds(valid.map((r) => [Number(r.latitude), Number(r.longitude)] as [number, number]));
        mapInstance.fitBounds(bounds, { padding: [36, 36], maxZoom: 13 });
      }
    }

    initMap();

    return () => {
      cancelled = true;
      if (mapInstance) {
        mapInstance.remove();
        mapInstance = null;
      }
    };
  }, [records]);

  return (
    <div className="relative h-[440px] w-full overflow-hidden rounded-[18px] bg-[var(--cb-well)] shadow-[inset_0_0_0_1px_var(--cb-line)]">
      <div
        ref={containerRef}
        className={`h-full w-full ${dark ? "[&_.leaflet-tile-pane]:brightness-90 [&_.leaflet-tile-pane]:contrast-95" : ""}`}
        aria-label="Interactive OpenStreetMap of geo-tagged road inspections"
      />
    </div>
  );
}
