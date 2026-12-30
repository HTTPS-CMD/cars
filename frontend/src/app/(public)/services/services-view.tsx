"use client";

import { ArrowLeft, Wrench } from "lucide-react";
import Link from "next/link";

import { Card, Skeleton } from "@/components/ui/misc";
import { PublicHero } from "@/features/common/public-content";
import { useApi } from "@/hooks/use-api";
import { formatNumber } from "@/lib/format";

export function ServicesView({ initialCats, initialServices }: { initialCats?: any[] | null; initialServices?: any[] | null }) {
  const cats = useApi<any[]>("/services/categories/", undefined, { initialData: initialCats ?? undefined });
  const services = useApi<any[]>("/services/", undefined, { initialData: initialServices ?? undefined });
  return (
    <>
      <PublicHero title="خدمات خودرو" subtitle="از تعویض روغن تا تعمیرات تخصصی گیربکس؛ خدمت مورد نیاز را انتخاب کنید." />
      <div className="container grid gap-5 py-10 md:grid-cols-2 lg:grid-cols-3">
        {cats.isLoading && Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-48 rounded-xl" />)}
        {cats.data?.map((c) => (
          <Card key={c.id} className="flex flex-col p-5">
            <div className="flex items-center gap-3"><Wrench className="h-9 w-9 rounded-lg bg-primary-soft p-2 text-primary" /><div><h2 className="font-bold">{c.name}</h2>
              <p className="text-xs text-muted-foreground">{formatNumber(c.workshops_count)} تعمیرگاه ارائه‌دهنده</p></div></div>
            <ul className="mt-4 flex-1 space-y-1.5 text-sm text-muted-foreground">{services.data?.filter((s) => s.category === c.id).map((s) => <li key={s.id}>• {s.name}</li>)}</ul>
            <Link href={`/workshops?category=${c.id}`} className="mt-4 flex items-center gap-1 text-sm font-semibold text-primary">یافتن تعمیرگاه <ArrowLeft className="h-4 w-4" /></Link>
          </Card>
        ))}
      </div>
    </>
  );
}
