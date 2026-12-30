"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/misc";
import { PublicHero } from "@/features/common/public-content";
import { useApi } from "@/hooks/use-api";
import { formatNumber, formatToman } from "@/lib/format";
import { cn } from "@/lib/utils";

export default function PricingPage() {
  const [aud, setAud] = useState<"workshop" | "supplier">("workshop");
  const plans = useApi<any[]>("/subscriptions/plans/", { audience: aud });
  return (
    <>
      <PublicHero title="تعرفه‌ها و طرح‌های عضویت" subtitle="استفاده مالکان خودرو از CARS رایگان است. برای کسب‌وکارها طرح مناسب را انتخاب کنید." />
      <div className="container py-12">
        <div className="mx-auto mb-8 flex w-fit rounded-xl border bg-card p-1">
          {([["workshop", "تعمیرگاه‌ها"], ["supplier", "تأمین‌کنندگان"]] as const).map(([k, l]) => (
            <button key={k} onClick={() => setAud(k)} aria-pressed={aud === k} className={cn("cursor-pointer rounded-lg px-5 py-2 text-sm font-semibold", aud === k ? "bg-primary text-primary-foreground" : "text-muted-foreground")}>{l}</button>
          ))}
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {plans.isLoading && Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-96 rounded-xl" />)}
          {plans.data?.map((p, i) => (
            <Card key={p.id} className={cn("flex flex-col p-6", i === 1 && "border-primary ring-2 ring-primary/20")}>
              <div className="flex items-center justify-between"><h2 className="text-lg font-bold">{p.name}</h2>{p.featured_listing && <Badge tone="accent">نمایش ویژه</Badge>}</div>
              <p className="mt-4 text-3xl font-black tabular-nums">{p.price ? formatToman(p.price) : "رایگان"}</p>
              <p className="text-sm text-muted-foreground">{p.price ? `برای ${formatNumber(p.duration_days)} روز` : "برای همیشه"}</p>
              <ul className="mt-6 flex-1 space-y-2.5 text-sm">{p.features.map((f: string) => <li key={f} className="flex gap-2"><Check className="h-5 w-5 shrink-0 text-success" />{f}</li>)}</ul>
              <Button asChild className="mt-6" variant={i === 1 ? "default" : "outline"}><Link href={`/register?type=${aud === "workshop" ? "mechanic" : "supplier"}`}>شروع کنید</Link></Button>
            </Card>
          ))}
        </div>
        <p className="mt-8 text-center text-sm text-muted-foreground">کارمزد فروش در بازار قطعات و پرداخت آنلاین تعمیرات طبق تنظیمات جاری پلتفرم محاسبه و در فاکتور نمایش داده می‌شود.</p>
      </div>
    </>
  );
}
