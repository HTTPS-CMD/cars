"use client";

import { Copy, Gift, Trophy, Users } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, LoadingBlock, PageHeader, StatCard } from "@/components/shared/page";
import { DataTable } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatNumber, formatToman, jDate } from "@/lib/format";

export default function Page() {
  const q = useApi<any>("/promotions/loyalty/");
  const offers = useApi<any[]>("/promotions/offers/");
  const [points, setPoints] = useState("");
  if (q.isLoading || !q.data) return <LoadingBlock />;
  const d = q.data;
  const link = typeof window !== "undefined" ? `${window.location.origin}/register?ref=${d.referral_code}` : "";
  return (
    <>
      <PageHeader title="باشگاه مشتریان" description="با هر خرید و ثبت نظر امتیاز بگیرید و آن را به اعتبار کیف پول تبدیل کنید." />
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard label="امتیاز فعلی" value={formatNumber(d.points)} icon={Trophy} />
          <StatCard label="سطح عضویت" value={d.tier_display} icon={Gift} tone="accent" />
          <StatCard label="ارزش امتیازها" value={formatToman(d.points * d.point_value)} icon={Gift} tone="success" />
          <StatCard label="دوستان معرفی‌شده" value={formatNumber(d.referrals.length)} icon={Users} tone="warning" />
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card><CardHeader><CardTitle>تبدیل امتیاز به اعتبار</CardTitle></CardHeader><CardContent className="space-y-3">
            <p className="text-sm text-muted-foreground">هر امتیاز معادل {formatToman(d.point_value)} است (حداقل ۱۰۰ امتیاز).</p>
            <div className="flex gap-2"><Input aria-label="تعداد امتیاز" inputMode="numeric" dir="ltr" value={points} onChange={(e) => setPoints(e.target.value.replace(/\D/g, ""))} />
              <Button disabled={!points} onClick={() => post("/promotions/loyalty/", { points: Number(points) }).then((r) => { toast.success(`${formatToman(r.credited)} به کیف پول اضافه شد.`); setPoints(""); q.refetch(); }).catch((e) => toast.error(e.message))}>تبدیل</Button></div>
          </CardContent></Card>
          <Card><CardHeader><CardTitle>دعوت از دوستان</CardTitle></CardHeader><CardContent className="space-y-3">
            <p className="text-sm text-muted-foreground">با اولین خرید دوستتان، {formatNumber(d.referral_reward)} امتیاز هدیه بگیرید.</p>
            <div className="flex gap-2"><Input readOnly dir="ltr" aria-label="لینک دعوت" value={link} /><Button variant="outline" size="icon" aria-label="کپی لینک" onClick={() => { navigator.clipboard.writeText(link); toast.success("کپی شد."); }}><Copy /></Button></div>
            <p className="text-sm">کد معرف: <span className="ltr font-bold">{d.referral_code}</span></p>
          </CardContent></Card>
        </div>
        {!!offers.data?.length && <Card><CardHeader><CardTitle>کدهای تخفیف فعال</CardTitle></CardHeader><CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {offers.data.map((c) => <div key={c.id} className="rounded-xl border-2 border-dashed border-accent/40 bg-accent-soft p-4"><p className="font-bold">{c.title}</p><p className="ltr mt-2 text-lg font-black text-accent">{c.code}</p>
            <p className="text-xs text-muted-foreground">{c.min_purchase ? `حداقل خرید ${formatToman(c.min_purchase)}` : ""} {c.ends_at ? `· تا ${jDate(c.ends_at)}` : ""}</p></div>)}</CardContent></Card>}
        <Card><CardHeader><CardTitle>تاریخچه امتیازها</CardTitle></CardHeader>
          <DataTable rows={d.transactions} columns={[{ key: "created_at", header: "تاریخ", render: (r: any) => jDate(r.created_at) }, { key: "description", header: "شرح" },
            { key: "points", header: "امتیاز", render: (r: any) => <span className={r.points > 0 ? "text-success" : "text-destructive"}>{r.points > 0 ? "+" : ""}{formatNumber(r.points)}</span> }]}
            empty={<EmptyState title="هنوز امتیازی کسب نکرده‌اید" />} /></Card>
      </div>
    </>
  );
}
