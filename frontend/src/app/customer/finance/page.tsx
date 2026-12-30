"use client";

import { Package, Receipt, Wallet, Wrench } from "lucide-react";
import { useState } from "react";

import { BarList, Donut } from "@/components/charts/charts";
import { EmptyState, LoadingBlock, PageHeader, StatCard } from "@/components/shared/page";
import { NativeSelect } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { formatNumber, formatToman } from "@/lib/format";

const GROUPS = [["month", "ماه"], ["year", "سال"], ["vehicle", "خودرو"], ["category", "نوع خدمت"], ["workshop", "تعمیرگاه"]];

export default function Page() {
  const [group, setGroup] = useState("month");
  const [year, setYear] = useState("");
  const q = useApi<any>("/customers/expenses/", { group_by: group, year });
  const wallet = useApi<any>("/finance/wallet/");
  const d = q.data;
  return (
    <>
      <PageHeader title="مرکز مالی" description="هزینه‌های نگهداری و خرید قطعه به تفکیک خودرو، زمان، خدمت و تعمیرگاه"
        actions={<>
          <NativeSelect className="w-40" aria-label="تفکیک بر اساس" value={group} onChange={(e) => setGroup(e.target.value)}>{GROUPS.map(([v, l]) => <option key={v} value={v}>بر اساس {l}</option>)}</NativeSelect>
          <NativeSelect className="w-32" aria-label="سال" value={year} onChange={(e) => setYear(e.target.value)}><option value="">همه سال‌ها</option>{[0, 1, 2, 3].map((i) => { const y = new Date().getFullYear() - i; return <option key={y} value={y}>{new Date(`${y}-06-01`).toLocaleDateString("fa-IR-u-ca-persian", { year: "numeric" })}</option>; })}</NativeSelect>
        </>} />
      {q.isLoading || !d ? <LoadingBlock /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="هزینه خدمات و تعمیرات" value={formatToman(d.service_total)} icon={Wrench} />
            <StatCard label="خرید قطعه" value={formatToman(d.parts_purchases_total)} icon={Package} tone="accent" />
            <StatCard label="تعداد سرویس‌ها" value={formatNumber(d.rows.reduce((s: number, r: any) => s + r.count, 0))} icon={Receipt} tone="success" />
            <StatCard label="موجودی کیف پول" value={formatToman(wallet.data?.wallet?.balance)} icon={Wallet} tone="warning" href="/customer/wallet" />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card><CardHeader><CardTitle>مبلغ هزینه</CardTitle></CardHeader><CardContent><BarList data={d.rows.map((r: any) => ({ label: r.label, value: r.total }))} /></CardContent></Card>
            <Card><CardHeader><CardTitle>تعداد سرویس</CardTitle></CardHeader><CardContent><Donut data={d.rows.map((r: any) => ({ label: r.label, value: r.count }))} /></CardContent></Card>
          </div>
          <Card><CardHeader><CardTitle>جدول تفکیکی</CardTitle></CardHeader>
            {d.rows.length === 0 ? <EmptyState title="هزینه‌ای ثبت نشده است" /> : (
              <table className="w-full text-sm"><thead><tr className="bg-muted/50 text-xs text-muted-foreground"><th className="p-3 text-right">عنوان</th><th className="p-3">تعداد</th><th className="p-3 text-left">مبلغ</th></tr></thead>
                <tbody>{d.rows.map((r: any) => <tr key={r.label} className="border-t"><td className="p-3">{r.label}</td><td className="p-3 text-center tabular-nums">{formatNumber(r.count)}</td><td className="p-3 text-left font-semibold tabular-nums">{formatToman(r.total)}</td></tr>)}</tbody></table>
            )}</Card>
        </div>
      )}
    </>
  );
}
