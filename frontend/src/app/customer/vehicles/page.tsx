"use client";

import { Car, Plus } from "lucide-react";
import Link from "next/link";

import { Plate } from "@/components/shared/misc";
import { EmptyState, ErrorState, LoadingBlock, PageHeader } from "@/components/shared/page";
import { Button } from "@/components/ui/button";
import { Card, Progress } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatKm, formatNumber, toFaDigits } from "@/lib/format";
import { useAuth } from "@/stores/auth";

function IncomingTransfers() {
  const me = useAuth((s) => s.user);
  const q = useApi<any[]>("/vehicles/transfers/");
  const rows = (q.data ?? []).filter((t) => t.status === "pending" && t.to_phone === me?.phone);
  if (!rows.length) return null;
  return (
    <Card className="mb-6 border-primary/30 bg-primary-soft/40 p-4">
      <p className="mb-2 font-bold">درخواست‌های انتقال مالکیت به شما</p>
      {rows.map((t) => (
        <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span>{t.from_name} قصد انتقال «{t.vehicle_name}» را دارد.</span>
          <span className="flex gap-2"><Button size="sm" onClick={() => post(`/vehicles/transfers/${t.id}/accept/`).then(() => location.reload())}>پذیرش</Button>
            <Button size="sm" variant="outline" onClick={() => post(`/vehicles/transfers/${t.id}/reject/`).then(() => q.refetch())}>رد</Button></span></div>
      ))}
    </Card>
  );
}

export default function VehiclesPage() {
  const q = useApi<any>("/vehicles/");
  const rows: any[] = q.data?.results ?? [];
  return (
    <>
      <PageHeader title="خودروهای من" actions={<Button asChild><Link href="/customer/vehicles/new"><Plus /> افزودن خودرو</Link></Button>} />
      <IncomingTransfers />
      {q.isLoading ? <LoadingBlock /> : q.error ? <ErrorState message={(q.error as Error).message} /> : rows.length === 0 ? (
        <Card><EmptyState icon={Car} title="خودرویی ثبت نشده" action={<Button asChild><Link href="/customer/vehicles/new">ثبت خودرو</Link></Button>} /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {rows.map((v) => (
            <Link key={v.id} href={`/customer/vehicles/${v.id}`} className="overflow-hidden rounded-xl border bg-card shadow-card transition-shadow hover:shadow-lift">
              <div className="relative grid h-36 place-items-center overflow-hidden bg-gradient-to-l from-primary-soft to-muted">{v.image ? <img src={v.image} alt={v.display_name} loading="lazy" className="absolute inset-0 h-full w-full object-cover" /> : <Car className="h-16 w-16 text-primary/40" />}</div>
              <div className="space-y-2 p-4">
                <div className="flex items-center justify-between"><p className="font-bold">{v.display_name}</p><Plate value={v.plate} /></div>
                <p className="text-sm text-muted-foreground">{v.brand_name} {v.model_name} · {toFaDigits(v.year)} · {v.fuel_type_display}</p>
                <p className="text-sm">کارکرد: <span className="font-semibold tabular-nums">{formatKm(v.current_mileage)}</span></p>
                <div className="flex items-center gap-2"><Progress value={v.health} tone={v.health > 75 ? "success" : v.health > 45 ? "warning" : "danger"} /><span className="text-xs tabular-nums">{formatNumber(v.health)}٪</span></div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
