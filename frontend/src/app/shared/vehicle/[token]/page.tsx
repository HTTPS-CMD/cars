"use client";

import { use } from "react";

import { Logo } from "@/components/shared/logo";
import { ErrorState, KeyValue, LoadingBlock } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { formatKm, formatNumber, formatToman, jDate, jDateTime, toFaDigits } from "@/lib/format";

export default function SharedVehicle({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const q = useApi<any>(`/vehicles/shared/${token}/`);
  if (q.isLoading) return <LoadingBlock />;
  if (q.error) return <main className="p-6"><ErrorState message={(q.error as Error).message} /></main>;
  const d = q.data;
  return (
    <main id="main" className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div className="flex items-center justify-between"><Logo /><span className="text-xs text-muted-foreground">گزارش رسمی سوابق سرویس — {jDateTime(d.generated_at)}</span></div>
      <Card><CardHeader><CardTitle>{d.vehicle.name}</CardTitle><span className="text-sm">امتیاز سلامت: {formatNumber(d.vehicle.health)}٪</span></CardHeader>
        <CardContent><KeyValue items={[["برند", d.vehicle.brand], ["مدل", d.vehicle.model], ["سال", toFaDigits(d.vehicle.year)], ["کارکرد", formatKm(d.vehicle.mileage)], ["سوخت", d.vehicle.fuel_type], ["گیربکس", d.vehicle.transmission]]} /></CardContent></Card>
      <Card><CardHeader><CardTitle>سوابق سرویس ({formatNumber(d.records.length)})</CardTitle></CardHeader>
        <ul className="divide-y">{d.records.map((r: any) => (
          <li key={r.id} className="p-5 text-sm"><div className="flex justify-between"><span className="font-semibold">{r.title}</span>{r.is_verified && <StatusBadge status="verified" label="ثبت‌شده توسط تعمیرگاه" />}</div>
            <p className="text-muted-foreground">{jDate(r.service_date)} · {formatKm(r.mileage)} · {r.workshop_name || "—"} · {formatToman(r.total)}</p>
            <ul className="mt-2 space-y-0.5 text-xs">{r.items.map((i: any) => <li key={i.id}>• {i.name} {i.manufacturer && `(${i.manufacturer})`} {i.specification}</li>)}</ul></li>
        ))}</ul></Card>
    </main>
  );
}
