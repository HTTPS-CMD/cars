"use client";

import { MapPin, Navigation } from "lucide-react";

import { cn } from "@/lib/utils";

export interface MapMarker {
  id: number | string;
  lat: number | string | null;
  lng: number | string | null;
  label: string;
  href?: string;
  active?: boolean;
}

/**
 * Provider-agnostic map. Without a configured provider key (development mode) it renders a schematic
 * projection of real coordinates — no tiles, no invented positions. With NEXT_PUBLIC_MAP_PROVIDER=osm it embeds
 * an OpenStreetMap frame centred on the markers. Directions are delegated to Neshan / Balad / Google.
 */
export function MapView({ markers, center, height = 320, className, onSelect }:
  { markers: MapMarker[]; center?: { lat: number; lng: number } | null; height?: number; className?: string; onSelect?: (id: MapMarker["id"]) => void; selectedId?: MapMarker["id"] | null }) {
  const pts = markers.filter((m) => m.lat !== null && m.lng !== null && m.lat !== "" && m.lng !== "").map((m) => ({ ...m, lat: Number(m.lat), lng: Number(m.lng) }));
  const provider = process.env.NEXT_PUBLIC_MAP_PROVIDER || "schematic";
  const all = center ? [...pts, { lat: center.lat, lng: center.lng }] : pts;
  if (!all.length) {
    return <div className={cn("grid place-items-center rounded-xl border bg-muted/50 text-sm text-muted-foreground", className)} style={{ height }}>مختصاتی برای نمایش ثبت نشده است</div>;
  }
  const lats = all.map((p) => p.lat), lngs = all.map((p) => p.lng);
  const pad = 0.01;
  const minLat = Math.min(...lats) - pad, maxLat = Math.max(...lats) + pad, minLng = Math.min(...lngs) - pad, maxLng = Math.max(...lngs) + pad;

  if (provider === "osm") {
    const bbox = `${minLng},${minLat},${maxLng},${maxLat}`;
    const marker = pts[0] ? `&marker=${pts[0].lat},${pts[0].lng}` : "";
    return <iframe title="نقشه" className={cn("w-full rounded-xl border", className)} style={{ height }} src={`https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik${marker}`} loading="lazy" />;
  }

  const x = (lng: number) => ((lng - minLng) / (maxLng - minLng || 1)) * 100;
  const y = (lat: number) => (1 - (lat - minLat) / (maxLat - minLat || 1)) * 100;
  return (
    <div className={cn("relative overflow-hidden rounded-xl border bg-[#EEF2F7]", className)} style={{ height }} role="region" aria-label="نقشه موقعیت‌ها">
      <div className="absolute inset-0 opacity-60" style={{ backgroundImage: "linear-gradient(#dbe3ee 1px, transparent 1px), linear-gradient(90deg, #dbe3ee 1px, transparent 1px)", backgroundSize: "32px 32px" }} />
      {center && (
        <span className="absolute -translate-x-1/2 -translate-y-1/2" style={{ left: `${x(center.lng)}%`, top: `${y(center.lat)}%` }} title="موقعیت شما">
          <span className="block h-4 w-4 rounded-full border-2 border-white bg-primary shadow ring-4 ring-primary/25" />
        </span>
      )}
      {pts.map((p) => (
        <button key={p.id} type="button" onClick={() => onSelect?.(p.id)} title={p.label}
          className="group absolute -translate-x-1/2 -translate-y-full cursor-pointer" style={{ left: `${x(p.lng)}%`, top: `${y(p.lat)}%` }}>
          <MapPin className={cn("h-8 w-8 drop-shadow transition-transform group-hover:scale-110", p.active ? "fill-accent text-white" : "fill-primary text-white")} aria-hidden />
          <span className="pointer-events-none absolute bottom-full left-1/2 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded-md bg-ink px-2 py-1 text-xs text-white group-hover:block group-focus:block">{p.label}</span>
        </button>
      ))}
      <span className="absolute bottom-2 left-2 rounded bg-card/80 px-2 py-0.5 text-[10px] text-muted-foreground">نمای شماتیک — برای مسیریابی از دکمه نشان/بلد استفاده کنید</span>
    </div>
  );
}

export function DirectionsLinks({ directions }: { directions?: Record<string, string> }) {
  if (!directions || !directions.neshan) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {[["neshan", "مسیریابی با نشان"], ["balad", "مسیریابی با بلد"], ["google", "Google Maps"]].map(([k, l]) => (
        <a key={k} href={directions[k]} target="_blank" rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium hover:bg-muted">
          <Navigation className="h-3.5 w-3.5" aria-hidden />{l}
        </a>
      ))}
    </div>
  );
}
