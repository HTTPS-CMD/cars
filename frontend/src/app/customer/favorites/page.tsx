"use client";

import { Heart, Trash2 } from "lucide-react";
import Link from "next/link";

import { Rating } from "@/components/shared/misc";
import { EmptyState, LoadingBlock, PageHeader } from "@/components/shared/page";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { del } from "@/lib/api";
import { formatToman } from "@/lib/format";

export default function Page() {
  const q = useApi<any>("/customers/favorites/");
  if (q.isLoading) return <LoadingBlock />;
  const d = q.data ?? { workshops: [], suppliers: [], products: [] };
  const remove = (id: number) => del("/customers/favorites/", { favorite_id: id }).then(() => q.refetch());
  const section = (title: string, rows: any[], href: (r: any) => string, sub: (r: any) => React.ReactNode) => (
    <Card><CardHeader><CardTitle>{title}</CardTitle></CardHeader>
      {rows.length === 0 ? <EmptyState icon={Heart} title="موردی ذخیره نشده" /> : <ul className="divide-y">{rows.map((r) => (
        <li key={r.favorite_id} className="flex items-center justify-between gap-3 px-5 py-3"><Link href={href(r)} className="min-w-0"><p className="truncate font-semibold hover:text-primary">{r.name}</p><div className="text-xs text-muted-foreground">{sub(r)}</div></Link>
          <Button size="icon-sm" variant="ghost" aria-label="حذف" onClick={() => remove(r.favorite_id)}><Trash2 className="text-destructive" /></Button></li>))}</ul>}
    </Card>
  );
  return (
    <>
      <PageHeader title="علاقه‌مندی‌ها" />
      <div className="grid gap-6 lg:grid-cols-3">
        {section("تعمیرگاه‌ها", d.workshops, (r) => `/customer/workshops/${encodeURIComponent(r.slug)}`, (r) => <>{r.city} · <Rating value={r.rating} /></>)}
        {section("تأمین‌کنندگان", d.suppliers, (r) => `/suppliers/${encodeURIComponent(r.slug)}`, (r) => <>{r.city} · <Rating value={r.rating} /></>)}
        {section("کالاها", d.products, (r) => `/customer/marketplace/${r.id}`, (r) => <>{r.supplier} · {formatToman(r.price)}</>)}
      </div>
    </>
  );
}
