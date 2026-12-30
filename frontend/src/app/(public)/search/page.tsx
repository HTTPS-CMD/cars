"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { EmptyState } from "@/components/shared/page";
import { Input } from "@/components/ui/input";
import { Card, CardHeader, CardTitle } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { formatToman } from "@/lib/format";
import { useAuth } from "@/stores/auth";

function SearchInner() {
  const sp = useSearchParams();
  const router = useRouter();
  const [term, setTerm] = useState(sp.get("q") ?? "");
  const [debounced, setDebounced] = useState(term);
  useEffect(() => { const t = setTimeout(() => setDebounced(term), 300); return () => clearTimeout(t); }, [term]);
  const q = useApi<any>(debounced.length >= 2 ? "/search/" : null, { q: debounced });
  const user = useAuth((s) => s.user);
  const history = useApi<string[]>(user ? "/search/history/" : null);
  const r = q.data?.results ?? {};
  const groups: [string, any[], (x: any) => string, (x: any) => string][] = [
    ["تعمیرگاه‌ها", r.workshops ?? [], (x) => `/workshops/${encodeURIComponent(x.slug)}`, (x) => `${x.name} — ${x.city}`],
    ["قطعات", r.products ?? [], (x) => `/marketplace/${x.id}`, (x) => `${x.name} — ${formatToman(x.base_price)}`],
    ["تأمین‌کنندگان", r.suppliers ?? [], (x) => `/suppliers/${encodeURIComponent(x.slug)}`, (x) => `${x.company_name} — ${x.city}`],
    ["خدمات", r.services ?? [], (x) => `/workshops?category=${x.category_id}`, (x) => `${x.name} (${x.category__name})`],
    ["برندهای خودرو", r.brands ?? [], (x) => `/marketplace?q=${encodeURIComponent(x.name)}`, (x) => x.name],
    ["مدل‌های خودرو", r.models ?? [], (x) => `/marketplace?q=${encodeURIComponent(x.name)}`, (x) => `${x.brand__name} ${x.name}`],
  ];
  return (
    <div className="container max-w-4xl space-y-5 py-10">
      <div className="relative"><Search className="pointer-events-none absolute right-4 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground" />
        <Input autoFocus className="h-14 pr-12 text-lg" placeholder="جستجو در تعمیرگاه‌ها، قطعات، خدمات و خودروها..." aria-label="جستجوی سراسری" value={term}
          onChange={(e) => { setTerm(e.target.value); router.replace(`/search?q=${encodeURIComponent(e.target.value)}`); }} /></div>
      {!debounced && history.data?.length ? <div className="flex flex-wrap gap-2">{history.data.map((h) => <button key={h} onClick={() => setTerm(h)} className="cursor-pointer rounded-full border bg-card px-3 py-1 text-sm hover:bg-muted">{h}</button>)}</div> : null}
      {q.data && q.data.total === 0 && <Card><EmptyState title="نتیجه‌ای یافت نشد" /></Card>}
      <div className="grid gap-4 md:grid-cols-2">
        {groups.filter(([, rows]) => rows.length).map(([title, rows, href, label]) => (
          <Card key={title}><CardHeader><CardTitle>{title}</CardTitle></CardHeader>
            <ul className="divide-y">{rows.map((x) => <li key={x.id}><Link className="block px-5 py-3 text-sm hover:bg-muted/50" href={href(x)}>{label(x)}</Link></li>)}</ul></Card>
        ))}
      </div>
    </div>
  );
}

export default function Page() {
  return <Suspense><SearchInner /></Suspense>;
}
