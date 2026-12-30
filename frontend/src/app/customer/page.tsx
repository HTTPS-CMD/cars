"use client";

import { AlertTriangle, CalendarClock, Car, Plus, Receipt, Wallet, Wrench } from "lucide-react";
import Link from "next/link";

import { TrendChart } from "@/components/charts/charts";
import { Money, Rating } from "@/components/shared/misc";
import { EmptyState, ErrorState, PageHeader, StatCard, StatGridSkeleton } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, Progress } from "@/components/ui/misc";
import { ScheduleCard } from "@/features/workshops/vehicle";
import { useApi } from "@/hooks/use-api";
import { formatKm, formatNumber, formatToman, jDate, jDateTime, relativeTime } from "@/lib/format";
import { useAuth } from "@/stores/auth";

export default function CustomerDashboard() {
  const user = useAuth((s) => s.user);
  const q = useApi<any>("/customers/dashboard/");
  const d = q.data;
  return (
    <>
      <PageHeader title={`سلام ${user?.first_name ?? ""}`} description="خلاصه وضعیت خودروها، سرویس‌ها و هزینه‌های شما"
        actions={<><Button asChild variant="outline"><Link href="/customer/vehicles/new"><Plus /> ثبت خودرو</Link></Button><Button asChild><Link href="/customer/workshops"><CalendarClock /> رزرو نوبت</Link></Button></>} />
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : !d ? <StatGridSkeleton /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="خودروهای ثبت‌شده" value={formatNumber(d.vehicles.length)} icon={Car} href="/customer/vehicles" />
            <StatCard label="سرویس‌های نزدیک" value={formatNumber(d.upcoming_maintenance.length)} icon={CalendarClock} tone="warning" href="/customer/maintenance" />
            <StatCard label="سرویس‌های عقب‌افتاده" value={formatNumber(d.overdue_maintenance.length)} icon={AlertTriangle} tone="danger" href="/customer/maintenance" />
            <StatCard label="هزینه نگهداری امسال" value={formatToman(d.expenses_this_year)} hint={`کل: ${formatToman(d.total_expenses)}`} icon={Wallet} tone="accent" href="/customer/finance" />
          </div>
          {d.vehicles.length === 0 ? (
            <Card><EmptyState icon={Car} title="هنوز خودرویی ثبت نکرده‌اید" description="با ثبت خودرو، برنامه سرویس دوره‌ای و یادآورها فعال می‌شود." action={<Button asChild><Link href="/customer/vehicles/new">ثبت اولین خودرو</Link></Button>} /></Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {d.vehicles.map((v: any) => (
                <Link key={v.id} href={`/customer/vehicles/${v.id}`} className="rounded-xl border bg-card p-4 shadow-card transition-shadow hover:shadow-lift">
                  <div className="flex items-center justify-between"><p className="font-bold">{v.name}</p><span className="text-xs text-muted-foreground">{v.plate}</span></div>
                  <p className="mt-1 text-sm text-muted-foreground">کارکرد: {formatKm(v.mileage)}</p>
                  <div className="mt-3 flex items-center gap-3"><Progress value={v.health} tone={v.health > 75 ? "success" : v.health > 45 ? "warning" : "danger"} /><span className="text-sm font-bold tabular-nums">{formatNumber(v.health)}٪</span></div>
                  <p className="mt-1 text-[11px] text-muted-foreground">شاخص سلامت نگهداری</p>
                </Link>
              ))}
            </div>
          )}
          <div className="grid gap-6 xl:grid-cols-3">
            <div className="space-y-4 xl:col-span-2">
              <div className="flex items-center justify-between"><h2 className="section-title">سرویس‌های پیش رو</h2><Link href="/customer/maintenance" className="text-sm text-primary">همه</Link></div>
              {[...d.overdue_maintenance, ...d.upcoming_maintenance].length === 0 ? <Card><EmptyState title="همه سرویس‌ها به‌روز هستند" /></Card> : (
                <div className="grid gap-3 md:grid-cols-2">{[...d.overdue_maintenance, ...d.upcoming_maintenance].slice(0, 4).map((s: any) => (
                  <ScheduleCard key={s.id} s={{ ...s, item_name: s.item, vehicle_name: s.vehicle, status_display: s.status === "overdue" ? "گذشته از موعد" : "نزدیک به موعد" }} />))}</div>
              )}
              <Card><CardHeader><CardTitle>هزینه‌های ماهانه نگهداری</CardTitle></CardHeader><CardContent><TrendChart data={d.monthly_expenses} name="هزینه" /></CardContent></Card>
            </div>
            <div className="space-y-4">
              <Card><CardHeader><CardTitle>نوبت‌های پیش رو</CardTitle><Link href="/customer/appointments" className="text-xs text-primary">همه</Link></CardHeader>
                <ul className="divide-y" >{d.upcoming_appointments.length === 0 ? <li><EmptyState title="نوبتی ندارید" /></li> : d.upcoming_appointments.map((a: any) => (
                  <li key={a.id}><Link href={`/customer/appointments/${a.id}`} className="block p-4 hover:bg-muted/40"><div className="flex justify-between text-sm"><span className="font-semibold">{a.workshop__name}</span><StatusBadge status={a.status} label={a.status === "confirmed" ? "تأیید شده" : "در انتظار"} /></div>
                    <p className="text-xs text-muted-foreground">{jDateTime(a.starts_at)}</p></Link></li>))}</ul></Card>
              {d.active_repairs.length > 0 && (
                <Card><CardHeader><CardTitle>تعمیرات در جریان</CardTitle></CardHeader><ul className="divide-y">{d.active_repairs.map((r: any) => (
                  <li key={r.id}><Link href={`/customer/repairs/${r.id}`} className="flex justify-between p-4 text-sm hover:bg-muted/40"><span><Wrench className="ml-1 inline h-4 w-4 text-primary" />{r.workshop__name}</span><StatusBadge status={r.status} label={r.number} /></Link></li>))}</ul></Card>
              )}
              <Card><CardHeader><CardTitle>فاکتورهای اخیر</CardTitle><Link href="/customer/invoices" className="text-xs text-primary">همه</Link></CardHeader>
                <ul className="divide-y">{d.recent_invoices.length === 0 ? <li><EmptyState icon={Receipt} title="فاکتوری ندارید" /></li> : d.recent_invoices.map((i: any) => (
                  <li key={i.id}><Link href={`/customer/invoices/${i.id}`} className="flex justify-between p-4 text-sm hover:bg-muted/40"><span className="ltr">{i.number}</span><Money value={i.total} /></Link></li>))}</ul></Card>
              {d.recommended_services?.length > 0 && (
                <Card><CardHeader><CardTitle>خدمات پیشنهادی</CardTitle></CardHeader><CardContent className="flex flex-wrap gap-2">
                  {d.recommended_services.map((s: any) => <Link key={s.id} href={`/customer/workshops?q=${encodeURIComponent(s.name)}`} className="rounded-full border px-3 py-1 text-sm hover:border-primary hover:text-primary">{s.name}</Link>)}</CardContent></Card>
              )}
              <Card><CardHeader><CardTitle>تعمیرگاه‌های نزدیک</CardTitle></CardHeader><ul className="divide-y">{d.nearby_workshops.map((w: any) => (
                <li key={w.id}><Link href={`/customer/workshops/${encodeURIComponent(w.slug)}`} className="flex items-center justify-between p-4 text-sm hover:bg-muted/40"><span>{w.name}<span className="block text-xs text-muted-foreground">{w.city}</span></span><Rating value={w.rating_avg} /></Link></li>))}</ul></Card>
              <Card><CardHeader><CardTitle>اعلان‌های مهم</CardTitle></CardHeader><ul className="divide-y">{d.notifications.map((n: any) => (
                <li key={n.id} className="p-4 text-sm"><p className="font-semibold">{n.title}</p><p className="text-xs text-muted-foreground">{n.body}</p><p className="text-[11px] text-muted-foreground">{relativeTime(n.created_at)}</p></li>))}</ul></Card>
            </div>
          </div>
          <Card><CardHeader><CardTitle>سوابق اخیر سرویس</CardTitle><Link href="/customer/service-history" className="text-xs text-primary">همه</Link></CardHeader>
            <ul className="divide-y">{d.recent_repairs.map((r: any) => (
              <li key={r.id} className="flex items-center justify-between p-4 text-sm"><span><span className="font-semibold">{r.title}</span><span className="block text-xs text-muted-foreground">{r.workshop_name} · {jDate(r.service_date)}</span></span><Money value={r.total} /></li>))}</ul></Card>
        </div>
      )}
    </>
  );
}
