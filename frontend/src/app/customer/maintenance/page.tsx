"use client";

import Link from "next/link";
import { useState } from "react";

import { EmptyState, LoadingBlock, PageHeader } from "@/components/shared/page";
import { NativeSelect } from "@/components/ui/input";
import { Card } from "@/components/ui/misc";
import { ScheduleCard } from "@/features/workshops/vehicle";
import { useApi } from "@/hooks/use-api";

const RANK: Record<string, number> = { overdue: 0, upcoming: 1, ok: 2, unknown: 3 };

export default function Page() {
  const [status, setStatus] = useState("");
  const q = useApi<any[]>("/maintenance/schedules/overview/");
  const vehicles = useApi<any>("/vehicles/");
  const names: Record<number, string> = Object.fromEntries((vehicles.data?.results ?? []).map((v: any) => [v.id, v.display_name]));
  const rows = (q.data ?? []).filter((s) => !status || s.status === status).sort((a, b) => RANK[a.status] - RANK[b.status]);
  return (
    <>
      <PageHeader title="برنامه سرویس دوره‌ای" description="موعدها بر اساس قواعد سازنده/مدیریت، کارکرد فعلی و آخرین سرویس ثبت‌شده محاسبه می‌شوند."
        actions={<NativeSelect className="w-44" aria-label="وضعیت" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">همه وضعیت‌ها</option><option value="overdue">گذشته از موعد</option><option value="upcoming">نزدیک به موعد</option><option value="ok">مناسب</option></NativeSelect>} />
      {q.isLoading ? <LoadingBlock /> : rows.length === 0 ? <Card><EmptyState title="موردی برای نمایش نیست" action={<Link className="text-primary" href="/customer/vehicles/new">ثبت خودرو</Link>} /></Card> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{rows.map((s) => <ScheduleCard key={s.id} s={{ ...s, vehicle_name: names[s.vehicle] }} />)}</div>
      )}
    </>
  );
}
