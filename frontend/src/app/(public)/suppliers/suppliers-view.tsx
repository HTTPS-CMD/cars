"use client";

import Link from "next/link";
import { useState } from "react";

import { Rating } from "@/components/shared/misc";
import { EmptyState } from "@/components/shared/page";
import { Input, NativeSelect } from "@/components/ui/input";
import { Badge, Card, Skeleton } from "@/components/ui/misc";
import { PublicHero } from "@/features/common/public-content";
import { useApi } from "@/hooks/use-api";
import { formatNumber } from "@/lib/format";

const TYPES = [["warehouse", "انبار بزرگ قطعات"], ["distributor", "پخش‌کننده عمده"], ["importer", "واردکننده"], ["manufacturer", "تولیدکننده"], ["regional", "پخش منطقه‌ای"], ["wholesaler", "عمده‌فروش"]];

export function SuppliersView({ initial, initialCats }: { initial?: any; initialCats?: any[] | null }) {
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [category, setCategory] = useState("");
  const cats = useApi<any[]>("/products/categories/", undefined, { initialData: initialCats ?? undefined });
  const q = useApi<any>("/suppliers/", { search, type, category }, { initialData: initial ?? undefined });
  return (
    <>
      <PublicHero title="فهرست تأمین‌کنندگان" subtitle="عمده‌فروشان، واردکنندگان و پخش‌کنندگان تأییدشده قطعات خودرو." />
      <div className="container space-y-5 py-8">
        <Card className="grid gap-3 p-4 sm:grid-cols-3">
          <Input placeholder="نام شرکت یا شهر" aria-label="جستجو" value={search} onChange={(e) => setSearch(e.target.value)} />
          <NativeSelect aria-label="نوع کسب‌وکار" value={type} onChange={(e) => setType(e.target.value)}><option value="">همه انواع</option>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</NativeSelect>
          <NativeSelect aria-label="دسته کالا" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">همه دسته‌ها</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</NativeSelect>
        </Card>
        {q.isLoading ? <div className="grid gap-4 md:grid-cols-3">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-40 rounded-xl" />)}</div> : !q.data?.results?.length ? <Card><EmptyState title="تأمین‌کننده‌ای یافت نشد" /></Card> : (
          <div className="grid gap-4 md:grid-cols-3">
            {q.data.results.map((s: any) => (
              <Link key={s.id} href={`/suppliers/${encodeURIComponent(s.slug)}`} className="rounded-xl border bg-card p-5 shadow-card transition-shadow hover:shadow-lift">
                <div className="flex items-start justify-between gap-2"><p className="font-bold">{s.company_name}</p>{s.is_featured && <Badge tone="accent">ویژه</Badge>}</div>
                <p className="mt-1 text-xs text-muted-foreground">{s.business_type_display} · {s.city}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">{s.categories.slice(0, 4).map((c: string) => <Badge key={c}>{c}</Badge>)}</div>
                <div className="mt-4 flex items-center justify-between border-t pt-3 text-xs"><Rating value={s.rating_avg} count={s.rating_count} /><span>{formatNumber(s.products_count)} کالا</span></div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
