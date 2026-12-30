import { Star } from "lucide-react";

import { formatNumber, formatToman } from "@/lib/format";
import { cn } from "@/lib/utils";

export function Money({ value, className, strong }: { value?: number | null; className?: string; strong?: boolean }) {
  return <span className={cn("tabular-nums", strong && "font-bold", className)}>{formatToman(value ?? 0)}</span>;
}

export function Rating({ value, count, size = "sm" }: { value?: number | string | null; count?: number; size?: "sm" | "md" }) {
  const v = Number(value || 0);
  return (
    <span className={cn("inline-flex items-center gap-1 tabular-nums", size === "sm" ? "text-xs" : "text-sm")} aria-label={`امتیاز ${formatNumber(v)} از ۵`}>
      <Star className={cn("fill-amber-400 text-amber-400", size === "sm" ? "h-3.5 w-3.5" : "h-4 w-4")} aria-hidden />
      <span className="font-semibold">{v ? formatNumber(v.toFixed(1)) : "جدید"}</span>
      {count ? <span className="text-muted-foreground">({formatNumber(count)})</span> : null}
    </span>
  );
}

export function StarInput({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return (
    <div className="flex flex-row-reverse justify-end gap-1" role="radiogroup" aria-label="امتیاز">
      {[5, 4, 3, 2, 1].map((n) => (
        <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${formatNumber(n)} ستاره`} onClick={() => onChange(n)}
          className="cursor-pointer p-0.5">
          <Star className={cn("h-7 w-7 transition-colors", n <= value ? "fill-amber-400 text-amber-400" : "text-muted-foreground/40")} />
        </button>
      ))}
    </div>
  );
}

export function Plate({ value }: { value?: string }) {
  if (!value) return <span className="text-muted-foreground">—</span>;
  return <span className="inline-flex items-center rounded-md border-2 border-slate-800 bg-white px-2 text-slate-900 py-0.5 text-xs font-bold tracking-wide">{value}</span>;
}
