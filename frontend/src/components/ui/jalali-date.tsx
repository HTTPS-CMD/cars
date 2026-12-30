"use client";

import * as Popover from "@radix-ui/react-popover";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";

import { NativeSelect } from "@/components/ui/input";
import { toFaDigits } from "@/lib/format";
import {
  JALALI_MONTHS, JALALI_WEEKDAYS, formatJalaliParts, isoToJalali, jalaliMonthLength, jalaliToIso, jalaliWeekday, todayJalali,
} from "@/lib/jalali";
import { cn } from "@/lib/utils";

interface BaseProps {
  id?: string;
  disabled?: boolean;
  className?: string;
  placeholder?: string;
  "aria-label"?: string;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
}

/** Jalali date picker. `value`/`onChange` use Gregorian ISO "YYYY-MM-DD" so the API contract is unchanged. */
export function JalaliDateInput({ value, onChange, clearable = true, ...rest }: BaseProps & { value?: string | null; onChange: (iso: string) => void; clearable?: boolean }) {
  const selected = isoToJalali(value);
  const [open, setOpen] = useState(false);
  const today = todayJalali();
  const [view, setView] = useState<{ jy: number; jm: number }>(() => ({ jy: (selected ?? today).jy, jm: (selected ?? today).jm }));

  const days = useMemo(() => {
    const lead = jalaliWeekday(view.jy, view.jm, 1);
    const len = jalaliMonthLength(view.jy, view.jm);
    return [...Array<null>(lead).fill(null), ...Array.from({ length: len }, (_, i) => i + 1)];
  }, [view]);

  const shift = (n: number) => setView((v) => {
    const idx = v.jy * 12 + (v.jm - 1) + n;
    return { jy: Math.floor(idx / 12), jm: (idx % 12) + 1 };
  });
  const pick = (jd: number) => { onChange(jalaliToIso(view.jy, view.jm, jd)); setOpen(false); };

  return (
    <Popover.Root open={open} onOpenChange={(o) => { setOpen(o); if (o) { const b = selected ?? today; setView({ jy: b.jy, jm: b.jm }); } }}>
      <Popover.Trigger asChild>
        <button type="button" id={rest.id} disabled={rest.disabled} aria-label={rest["aria-label"]} aria-invalid={rest["aria-invalid"]} aria-describedby={rest["aria-describedby"]}
          className={cn("flex h-10 w-full cursor-pointer items-center justify-between gap-2 rounded-lg border bg-card px-3 text-sm transition-colors hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:cursor-not-allowed disabled:opacity-50", rest.className)}>
          <span className={cn("tabular-nums", !selected && "text-muted-foreground")}>{selected ? toFaDigits(formatJalaliParts(selected)) : rest.placeholder ?? "انتخاب تاریخ"}</span>
          <CalendarDays className="h-4 w-4 text-muted-foreground" aria-hidden />
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content dir="rtl" align="start" sideOffset={6} collisionPadding={12} className="z-[200] w-72 rounded-xl border bg-card p-3 shadow-lift">
          <div className="mb-2 flex items-center justify-between gap-1">
            <button type="button" className="cursor-pointer rounded-md p-1.5 hover:bg-muted" aria-label="ماه بعد" onClick={() => shift(1)}><ChevronLeft className="h-4 w-4" /></button>
            <div className="flex items-center gap-1">
              <NativeSelect aria-label="ماه" className="h-8 w-28 pl-7 pr-2 text-xs" value={view.jm} onChange={(e) => setView((v) => ({ ...v, jm: Number(e.target.value) }))}>
                {JALALI_MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
              </NativeSelect>
              <NativeSelect aria-label="سال" className="h-8 w-24 pl-7 pr-2 text-xs" value={view.jy} onChange={(e) => setView((v) => ({ ...v, jy: Number(e.target.value) }))}>
                {Array.from({ length: 31 }, (_, i) => today.jy - 15 + i).concat(selected && Math.abs(selected.jy - today.jy) > 15 ? [selected.jy] : []).sort((a, b) => a - b)
                  .map((y) => <option key={y} value={y}>{toFaDigits(y)}</option>)}
              </NativeSelect>
            </div>
            <button type="button" className="cursor-pointer rounded-md p-1.5 hover:bg-muted" aria-label="ماه قبل" onClick={() => shift(-1)}><ChevronRight className="h-4 w-4" /></button>
          </div>
          <div className="grid grid-cols-7 gap-0.5 text-center text-[11px] text-muted-foreground">
            {JALALI_WEEKDAYS.map((w) => <span key={w} className="py-1 font-semibold">{w}</span>)}
          </div>
          <div className="grid grid-cols-7 gap-0.5">
            {days.map((d, i) => {
              if (d === null) return <span key={`e${i}`} />;
              const isSel = !!selected && selected.jy === view.jy && selected.jm === view.jm && selected.jd === d;
              const isToday = today.jy === view.jy && today.jm === view.jm && today.jd === d;
              const friday = (i % 7) === 6;
              return (
                <button key={d} type="button" onClick={() => pick(d)} aria-pressed={isSel}
                  className={cn("h-9 cursor-pointer rounded-lg text-sm tabular-nums transition-colors hover:bg-primary-soft", friday && "text-destructive", isToday && "border border-primary", isSel && "bg-primary font-bold text-white hover:bg-primary")}>
                  {toFaDigits(d)}
                </button>
              );
            })}
          </div>
          <div className="mt-2 flex items-center justify-between border-t pt-2 text-xs">
            <button type="button" className="cursor-pointer text-primary hover:underline" onClick={() => { onChange(jalaliToIso(today.jy, today.jm, today.jd)); setOpen(false); }}>امروز</button>
            {clearable && <button type="button" className="cursor-pointer text-muted-foreground hover:underline" onClick={() => { onChange(""); setOpen(false); }}>پاک کردن</button>}
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

const pad = (n: number) => String(n).padStart(2, "0");
const HOURS = Array.from({ length: 24 }, (_, i) => pad(i));
const MINUTES = Array.from({ length: 12 }, (_, i) => pad(i * 5));

/** 24-hour time input ("HH:mm"), independent of browser locale (no AM/PM). */
export function TimeInput({ value, onChange, disabled, className, id, ...rest }: BaseProps & { value?: string | null; onChange: (v: string) => void }) {
  const [h, m] = (value && /^\d{2}:\d{2}/.test(value) ? value.slice(0, 5) : "").split(":");
  const minutes = m && !MINUTES.includes(m) ? [...MINUTES, m].sort() : MINUTES;
  const set = (nh: string, nm: string) => onChange(nh || nm ? `${nh || "00"}:${nm || "00"}` : "");
  return (
    <div dir="ltr" className={cn("flex items-center gap-1", className)} role="group" aria-label={rest["aria-label"] ?? "ساعت"}>
      <NativeSelect id={id} aria-label="ساعت" disabled={disabled} className="h-10 w-[5rem] pl-7 pr-2" value={h ?? ""} onChange={(e) => set(e.target.value, m ?? "00")}>
        <option value="">--</option>{HOURS.map((x) => <option key={x} value={x}>{toFaDigits(x)}</option>)}
      </NativeSelect>
      <span aria-hidden>:</span>
      <NativeSelect aria-label="دقیقه" disabled={disabled} className="h-10 w-[5rem] pl-7 pr-2" value={m ?? ""} onChange={(e) => set(h ?? "00", e.target.value)}>
        <option value="">--</option>{minutes.map((x) => <option key={x} value={x}>{toFaDigits(x)}</option>)}
      </NativeSelect>
    </div>
  );
}

/** Jalali date + 24h time. Value is local "YYYY-MM-DDTHH:mm" (same shape as <input type="datetime-local">). */
export function JalaliDateTimeInput({ value, onChange, ...rest }: BaseProps & { value?: string | null; onChange: (v: string) => void }) {
  const [d = "", t = ""] = (value ?? "").split("T");
  const time = t.slice(0, 5);
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1"><JalaliDateInput {...rest} value={d} onChange={(nd) => onChange(nd ? `${nd}T${time || "08:00"}` : "")} /></div>
      <TimeInput disabled={rest.disabled || !d} value={time} onChange={(nt) => d && onChange(`${d}T${nt || "00:00"}`)} />
    </div>
  );
}
