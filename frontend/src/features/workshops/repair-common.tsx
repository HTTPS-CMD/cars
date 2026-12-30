"use client";

import { Check } from "lucide-react";

import { Money } from "@/components/shared/misc";
import { StatusBadge } from "@/components/shared/status";
import { formatNumber, formatToman } from "@/lib/format";
import { cn } from "@/lib/utils";

const STEPS = [
  ["received", "پذیرش"], ["inspection", "بازدید"], ["awaiting_approval", "تأیید برآورد"], ["awaiting_parts", "تأمین قطعه"],
  ["in_progress", "تعمیر"], ["quality_check", "کنترل کیفیت"], ["ready", "آماده تحویل"], ["delivered", "تحویل"],
];
const ORDER = ["draft", "received", "inspection", "awaiting_approval", "awaiting_parts", "parts_ordered", "parts_received", "in_progress", "quality_check", "ready", "delivered"];

export function RepairStepper({ status }: { status: string }) {
  if (status === "cancelled") return <StatusBadge status="cancelled" label="لغو شده" />;
  const idx = ORDER.indexOf(status);
  return (
    <ol className="flex w-full items-center gap-1 overflow-x-auto pb-2 scrollbar-thin" aria-label="مراحل تعمیر">
      {STEPS.map(([key, label], i) => {
        const done = ORDER.indexOf(key) < idx || status === "delivered";
        const current = key === status || (key === "awaiting_parts" && ["parts_ordered", "parts_received"].includes(status));
        return (
          <li key={key} className="flex min-w-[88px] flex-1 flex-col items-center gap-1.5 text-center" aria-current={current ? "step" : undefined}>
            <div className="flex w-full items-center">
              <span className={cn("h-0.5 flex-1", i === 0 ? "opacity-0" : done || current ? "bg-primary" : "bg-border")} />
              <span className={cn("grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 text-xs font-bold",
                done ? "border-primary bg-primary text-primary-foreground" : current ? "border-primary bg-primary-soft text-primary" : "border-border bg-card text-muted-foreground")}>
                {done ? <Check className="h-3.5 w-3.5" /> : formatNumber(i + 1)}
              </span>
              <span className={cn("h-0.5 flex-1", i === STEPS.length - 1 ? "opacity-0" : done ? "bg-primary" : "bg-border")} />
            </div>
            <span className={cn("text-[11px]", current ? "font-bold text-primary" : "text-muted-foreground")}>{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function RepairTotals({ o }: { o: any }) {
  return (
    <div className="space-y-1 text-sm">
      <p className="flex justify-between"><span>دستمزد</span><Money value={o.labor_total} /></p>
      <p className="flex justify-between"><span>قطعات</span><Money value={o.parts_total} /></p>
      {o.other_total > 0 && <p className="flex justify-between"><span>سایر</span><Money value={o.other_total} /></p>}
      {o.discount_total > 0 && <p className="flex justify-between text-success"><span>تخفیف</span><span>−{formatToman(o.discount_total)}</span></p>}
      {o.tax_amount > 0 && <p className="flex justify-between"><span>مالیات ({formatNumber(o.tax_rate_bp / 100)}٪)</span><Money value={o.tax_amount} /></p>}
      <p className="flex justify-between border-t pt-1 text-base font-bold"><span>جمع کل</span><Money value={o.total} /></p>
      {o.approved_total > 0 && <p className="flex justify-between text-xs text-muted-foreground"><span>مبلغ تأییدشده توسط مشتری</span><span>{formatToman(o.approved_total)}</span></p>}
    </div>
  );
}
