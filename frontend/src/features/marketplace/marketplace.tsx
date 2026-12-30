"use client";

import { CheckCircle2, GitCompare, Heart, Minus, PackageCheck, Plus, Search, ShieldCheck, ShoppingCart, Truck, XCircle } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Rating } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock } from "@/components/shared/page";
import { Pagination } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi } from "@/hooks/use-api";
import { get, post } from "@/lib/api";
import { formatNumber, formatToman } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useAuth } from "@/stores/auth";

const COMPARE_KEY = "cars-compare";
export function getCompare(): number[] {
  try {
    return JSON.parse(localStorage.getItem(COMPARE_KEY) || "[]");
  } catch {
    return [];
  }
}
export function toggleCompare(id: number) {
  const cur = getCompare();
  const next = cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id].slice(-6);
  try {
    localStorage.setItem(COMPARE_KEY, JSON.stringify(next));
  } catch {
    /* storage unavailable */
  }
  return next;
}

export async function addToCart(productId: number, quantity: number, router?: ReturnType<typeof useRouter>) {
  if (!useAuth.getState().user) {
    router?.push("/login");
    return;
  }
  try {
    await post("/orders/cart/", { product: productId, quantity });
    toast.success("به سبد خرید اضافه شد.");
  } catch (e: any) {
    toast.error(e.message);
  }
}

export function ProductCard({ p, base }: { p: any; base: string }) {
  const router = useRouter();
  return (
    <div className="group flex flex-col overflow-hidden rounded-xl border bg-card shadow-card transition-shadow hover:shadow-lift">
      <Link href={`${base}/${p.id}`} aria-label={p.name} tabIndex={-1} className="relative grid aspect-[4/3] place-items-center overflow-hidden bg-muted/60">
        {p.image ? <img src={p.image} alt={p.name} className="absolute inset-0 h-full w-full object-cover" loading="lazy" /> : <PackageCheck className="h-12 w-12 text-muted-foreground/40" aria-hidden />}
        {p.price?.source === "promo" && <Badge tone="accent" className="absolute right-2 top-2">فروش ویژه</Badge>}
      </Link>
      <div className="flex flex-1 flex-col p-3">
        <p className="text-[11px] text-muted-foreground">{p.brand_name || p.category_name}</p>
        <Link href={`${base}/${p.id}`} className="mt-0.5 line-clamp-2 min-h-[2.75rem] text-sm font-semibold leading-snug hover:text-primary">{p.name}</Link>
        <p className="mt-1 truncate text-xs text-muted-foreground">{p.supplier_name} · {p.supplier_city}</p>
        <div className="mt-auto flex items-end justify-between gap-2 pt-3">
          <div>
            {p.price?.unit_price ? (
              <>
                {p.price.unit_price < p.base_price && <p className="text-xs text-muted-foreground line-through">{formatToman(p.base_price, false)}</p>}
                <p className="font-bold tabular-nums">{formatToman(p.price.unit_price)}</p>
              </>
            ) : <p className="text-sm font-semibold text-accent">قیمت توافقی</p>}
            <p className={cn("text-[11px]", p.stock > 0 ? "text-success" : "text-destructive")}>{p.stock > 0 ? `موجود: ${formatNumber(p.stock)}` : "ناموجود"}</p>
          </div>
          <Button size="icon-sm" aria-label={`افزودن ${p.name} به سبد`} disabled={p.stock <= 0} onClick={() => addToCart(p.id, p.min_order_qty || 1, router)}><ShoppingCart /></Button>
        </div>
      </div>
    </div>
  );
}

export function Marketplace({ base, initial }: { base: string; initial?: { list?: any; cats?: any[]; brands?: any[]; vbrands?: any[] } }) {
  const sp = useSearchParams();
  const { user } = useAuth();
  const [filters, setFilters] = useState<Record<string, string>>({ q: sp.get("q") ?? "", category: sp.get("category") ?? "", brand: "", vehicle: sp.get("vehicle") ?? "",
    vehicle_brand: "", vehicle_model: "", vehicle_year: "", in_stock: "", ordering: "", oem: "", condition: "" });
  const [page, setPage] = useState(1);
  const cats = useApi<any[]>("/products/categories/", undefined, { initialData: initial?.cats ?? undefined });
  const brands = useApi<any[]>("/products/brands/", undefined, { initialData: initial?.brands ?? undefined });
  const vbrands = useApi<any[]>("/vehicles/brands/", undefined, { initialData: initial?.vbrands ?? undefined });
  const vmodels = useApi<any[]>(filters.vehicle_brand ? "/vehicles/models/" : null, { brand: filters.vehicle_brand });
  const myVehicles = useApi<any>(user ? "/vehicles/" : null);
  const q = useApi<any>("/products/", { ...filters, page }, { initialData: initial?.list ?? undefined });
  const set = (k: string, v: string) => { setFilters((f) => ({ ...f, [k]: v })); setPage(1); };
  const rows: any[] = q.data?.results ?? [];

  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-[1fr_auto]">
          <div className="relative">
            <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input className="h-11 pr-9" placeholder="نام قطعه، کد فنی، OEM یا برند..." aria-label="جستجوی قطعه" value={filters.q} onChange={(e) => set("q", e.target.value)} />
          </div>
          <NativeSelect className="h-11 md:w-52" aria-label="مرتب‌سازی" value={filters.ordering} onChange={(e) => set("ordering", e.target.value)}>
            <option value="">مرتبط‌ترین</option><option value="price">ارزان‌ترین</option><option value="-price">گران‌ترین</option>
            <option value="popular">پرفروش‌ترین</option><option value="newest">جدیدترین</option><option value="rating">بیشترین امتیاز</option>
          </NativeSelect>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-6">
          {user && myVehicles.data?.results?.length ? (
            <NativeSelect aria-label="خودروی من" value={filters.vehicle} onChange={(e) => set("vehicle", e.target.value)}>
              <option value="">سازگار با خودروی من...</option>
              {myVehicles.data.results.map((v: any) => <option key={v.id} value={v.id}>{v.display_name}</option>)}
            </NativeSelect>
          ) : null}
          <NativeSelect aria-label="برند خودرو" value={filters.vehicle_brand} onChange={(e) => { set("vehicle_brand", e.target.value); set("vehicle_model", ""); }}>
            <option value="">برند خودرو</option>{vbrands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="مدل خودرو" value={filters.vehicle_model} disabled={!filters.vehicle_brand} onChange={(e) => set("vehicle_model", e.target.value)}>
            <option value="">مدل خودرو</option>{vmodels.data?.map((m: any) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </NativeSelect>
          <Input aria-label="سال تولید" placeholder="سال تولید (مثلاً ۱۳۹۸)" inputMode="numeric" value={filters.vehicle_year} onChange={(e) => set("vehicle_year", e.target.value.replace(/[^\d۰-۹]/g, ""))} />
          <NativeSelect aria-label="دسته" value={filters.category} onChange={(e) => set("category", e.target.value)}>
            <option value="">همه دسته‌ها</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="برند قطعه" value={filters.brand} onChange={(e) => set("brand", e.target.value)}>
            <option value="">همه برندها</option>{brands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </NativeSelect>
          <label className="flex h-10 cursor-pointer items-center gap-2 rounded-lg border px-3 text-sm">
            <input type="checkbox" checked={filters.in_stock === "1"} onChange={(e) => set("in_stock", e.target.checked ? "1" : "")} /> فقط موجود
          </label>
        </div>
      </Card>
      <p className="text-sm text-muted-foreground">{q.data ? `${formatNumber(q.data.count)} کالا` : ""}</p>
      {q.isLoading ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="aspect-[3/4] rounded-xl" />)}</div>
      ) : q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : rows.length === 0 ? (
        <Card><EmptyState title="کالایی یافت نشد" description="عبارت جستجو یا فیلترها را تغییر دهید؛ برای قطعات خاص می‌توانید استعلام قیمت ارسال کنید." /></Card>
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">{rows.map((p) => <ProductCard key={p.id} p={p} base={base} />)}</div>
      )}
      {q.data && <Card><Pagination page={page} count={q.data.count} onChange={setPage} /></Card>}
    </div>
  );
}

export function ProductDetail({ id, base, compareHref, initial, initialAlternatives }: { id: string; base: string; compareHref?: string; initial?: any; initialAlternatives?: any[] }) {
  const q = useApi<any>(`/products/${id}/`, undefined, { initialData: initial ?? undefined });
  const alternatives = useApi<any[]>(`/products/${id}/alternatives/`, undefined, { initialData: initialAlternatives ?? undefined });
  const { user } = useAuth();
  const myVehicles = useApi<any>(user ? "/vehicles/" : null);
  const [qty, setQty] = useState(1);
  const [quote, setQuote] = useState<any>(null);
  const [compat, setCompat] = useState<any>(null);
  const router = useRouter();
  const p = q.data;
  useEffect(() => { if (p) setQty(p.min_order_qty || 1); }, [p]);
  useEffect(() => {
    if (!p) return;
    const t = setTimeout(() => get(`/products/${id}/quote/`, { quantity: qty }).then(setQuote).catch((e) => setQuote({ error: e.message })), 250);
    return () => clearTimeout(t);
  }, [qty, p, id]);
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error || !p) return <ErrorState message={(q.error as Error)?.message} />;
  const checkCompat = (vid: string) => vid && get(`/products/${id}/compatibility/`, { vehicle: vid }).then(setCompat).catch((e) => toast.error(e.message));

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-[1fr_1fr_340px]">
        <Card className="relative grid aspect-square place-items-center overflow-hidden bg-muted/50 lg:aspect-auto">
          {p.images?.length ? <img src={p.images[0].image} alt={p.name} className="absolute inset-0 h-full w-full object-contain p-2" /> : <PackageCheck className="h-24 w-24 text-muted-foreground/30" aria-hidden />}
        </Card>
        <div className="space-y-4">
          <div>
            <p className="text-sm text-muted-foreground">{p.brand_name} · {p.category_name}</p>
            <h1 className="mt-1 text-xl font-bold leading-9">{p.name}</h1>
            <div className="mt-2 flex flex-wrap gap-2"><Rating value={p.rating_avg} count={p.rating_count} /><Badge>{p.condition_display}</Badge>
              {p.warranty_months > 0 && <Badge tone="success"><ShieldCheck className="h-3 w-3" /> {formatNumber(p.warranty_months)} ماه گارانتی</Badge>}</div>
          </div>
          <KeyValue cols={1} items={[["کد کالا (SKU)", <span className="ltr" key="s">{p.sku}</span>], ["کد OEM", <span className="ltr" key="o">{p.oem_code || "—"}</span>],
            ["شماره فنی سازنده", <span className="ltr" key="m">{p.manufacturer_part_number || "—"}</span>], ["کشور سازنده", p.country_of_origin || "—"],
            ["حداقل سفارش", `${formatNumber(p.min_order_qty)} ${p.unit_display}`], ["ارسال", p.shipping_info || "—"]]} />
          <Card>
            <CardHeader><CardTitle>قیمت‌گذاری پلکانی عمده</CardTitle></CardHeader>
            <CardContent className="p-0">
              <table className="w-full text-sm">
                <thead><tr className="bg-muted/50 text-xs text-muted-foreground"><th className="px-4 py-2 text-right">تعداد</th><th className="px-4 py-2 text-left">قیمت واحد</th></tr></thead>
                <tbody>
                  {(p.tiers?.length ? p.tiers : [{ id: 0, min_quantity: 1, max_quantity: null, unit_price: p.base_price }]).map((t: any) => (
                    <tr key={t.id} className="border-t"><td className="px-4 py-2">{formatNumber(t.min_quantity)}{t.max_quantity ? ` تا ${formatNumber(t.max_quantity)}` : " به بالا"}</td>
                      <td className="px-4 py-2 text-left font-semibold tabular-nums">{t.is_negotiable ? "توافقی (استعلام)" : formatToman(t.unit_price)}</td></tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </div>
        <Card className="h-fit lg:sticky lg:top-24">
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">تعداد</span>
              <div className="flex items-center gap-1">
                <Button size="icon-sm" variant="outline" aria-label="کاهش" onClick={() => setQty(Math.max(p.min_order_qty || 1, qty - 1))}><Minus /></Button>
                <Input className="h-8 w-16 text-center tabular-nums" aria-label="تعداد" value={qty} inputMode="numeric" onChange={(e) => setQty(Math.max(1, Number(e.target.value.replace(/\D/g, "")) || 1))} />
                <Button size="icon-sm" variant="outline" aria-label="افزایش" onClick={() => setQty(qty + 1)}><Plus /></Button>
              </div>
            </div>
            {quote?.error ? <p className="rounded-lg bg-warning-soft p-3 text-sm text-warning">{quote.error}</p> : quote && (
              <div className="space-y-1 rounded-lg bg-muted/60 p-3 text-sm">
                <p className="flex justify-between"><span>قیمت واحد</span><span className="font-semibold tabular-nums">{formatToman(quote.unit_price)}</span></p>
                {quote.savings > 0 && <p className="flex justify-between text-success"><span>صرفه‌جویی</span><span className="tabular-nums">{formatToman(quote.savings)}</span></p>}
                <p className="flex justify-between border-t pt-1 text-base font-bold"><span>جمع</span><span className="tabular-nums">{formatToman(quote.total)}</span></p>
              </div>
            )}
            <p className={cn("flex items-center gap-1.5 text-sm", p.stock > 0 ? "text-success" : "text-destructive")}><Truck className="h-4 w-4" />{p.stock > 0 ? `${formatNumber(p.stock)} عدد آماده ارسال` : "ناموجود"}</p>
            <Button className="w-full" size="lg" disabled={p.stock <= 0 || !!quote?.error} onClick={() => addToCart(p.id, qty, router)}><ShoppingCart /> افزودن به سبد</Button>
            <div className="grid grid-cols-2 gap-2">
              <Button variant="outline" size="sm" onClick={() => { toggleCompare(p.id); toast.success("به فهرست مقایسه اضافه شد."); }}><GitCompare /> مقایسه</Button>
              <Button variant="outline" size="sm" onClick={() => (user ? post("/customers/favorites/", { kind: "product", id: p.id }).then(() => toast.success("ذخیره شد.")) : router.push("/login"))}><Heart /> ذخیره</Button>
            </div>
            {compareHref && <Link href={compareHref} className="block text-center text-xs text-primary hover:underline">مشاهده فهرست مقایسه</Link>}
            <div className="border-t pt-3 text-sm">
              <p className="font-semibold">{p.supplier_detail.name}</p>
              <p className="text-xs text-muted-foreground">{p.supplier_detail.city} · <Rating value={p.supplier_detail.rating} count={p.supplier_detail.rating_count} /></p>
              {p.supplier_detail.return_policy && <p className="mt-2 text-xs leading-6 text-muted-foreground">{p.supplier_detail.return_policy}</p>}
            </div>
          </CardContent>
        </Card>
      </div>
      <Tabs defaultValue="compat">
        <TabsList>
          <TabsTrigger value="compat">سازگاری با خودرو</TabsTrigger>
          <TabsTrigger value="specs">مشخصات</TabsTrigger>
          <TabsTrigger value="alt">مقایسه تأمین‌کنندگان ({formatNumber(alternatives.data?.length ?? 0)})</TabsTrigger>
        </TabsList>
        <TabsContent value="compat">
          <Card>
            <CardContent className="space-y-4">
              {user && myVehicles.data?.results?.length > 0 && (
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                  <span className="text-sm font-medium">بررسی برای خودروی من:</span>
                  <NativeSelect className="sm:w-64" aria-label="انتخاب خودرو" onChange={(e) => checkCompat(e.target.value)} defaultValue="">
                    <option value="">انتخاب خودرو</option>{myVehicles.data.results.map((v: any) => <option key={v.id} value={v.id}>{v.display_name}</option>)}
                  </NativeSelect>
                  {compat && (compat.compatible ? <Badge tone="success"><CheckCircle2 className="h-3 w-3" /> سازگار است{compat.verified ? " (تأییدشده)" : ""}</Badge>
                    : <Badge tone="danger"><XCircle className="h-3 w-3" /> با این خودرو سازگار نیست</Badge>)}
                </div>
              )}
              {p.compatibilities?.length ? (
                <ul className="grid gap-2 sm:grid-cols-2">
                  {p.compatibilities.map((c: any) => (
                    <li key={c.id} className="flex items-center justify-between rounded-lg border p-3 text-sm">
                      <span>{c.brand_name} {c.model_name} {c.trim_name} {c.engine_name && `(${c.engine_name})`}</span>
                      <span className="text-xs text-muted-foreground">{c.year_from || c.year_to ? `${formatNumber(c.year_from ?? "")} تا ${c.year_to ? formatNumber(c.year_to) : "کنون"}` : "همه سال‌ها"}{c.is_verified && " ✓"}</span>
                    </li>
                  ))}
                </ul>
              ) : <EmptyState title="اطلاعات سازگاری ثبت نشده است" />}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="specs">
          <Card><CardContent className="space-y-4 text-sm leading-7">
            <p>{p.description}</p>
            {p.specifications?.length > 0 && <KeyValue items={p.specifications.map((s: any) => [s.name, s.value])} />}
            {p.oem_numbers?.length > 0 && <p className="text-xs text-muted-foreground">شماره‌های مرجع: <span className="ltr">{p.oem_numbers.map((o: any) => o.number).join(" , ")}</span></p>}
          </CardContent></Card>
        </TabsContent>
        <TabsContent value="alt">
          {alternatives.data?.length ? (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{alternatives.data.map((a: any) => <ProductCard key={a.id} p={a} base={base} />)}</div>
          ) : <Card><EmptyState title="کالای مشابه از تأمین‌کننده دیگر یافت نشد" /></Card>}
        </TabsContent>
      </Tabs>
    </div>
  );
}

export function CompareView({ base }: { base: string }) {
  const [ids, setIds] = useState<number[]>([]);
  const [qty, setQty] = useState(1);
  useEffect(() => setIds(getCompare()), []);
  const q = useApi<any[]>(ids.length ? "/products/compare/" : null, { ids: ids.join(","), quantity: qty });
  const router = useRouter();
  if (!ids.length) return <Card><EmptyState icon={GitCompare} title="فهرست مقایسه خالی است" description="از صفحه هر کالا گزینه «مقایسه» را بزنید." action={<Button asChild><Link href={base}>رفتن به بازار قطعات</Link></Button>} /></Card>;
  const rows = q.data ?? [];
  const best = rows.filter((r) => r.quote?.unit_price).sort((a, b) => a.quote.unit_price - b.quote.unit_price)[0]?.id;
  return (
    <Card>
      <div className="flex items-center gap-3 border-b p-4">
        <span className="text-sm">تعداد مورد نیاز:</span>
        <Input className="w-24" inputMode="numeric" aria-label="تعداد" value={qty} onChange={(e) => setQty(Math.max(1, Number(e.target.value.replace(/\D/g, "")) || 1))} />
      </div>
      {q.isLoading ? <LoadingBlock /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead><tr className="bg-muted/50 text-xs text-muted-foreground">
              {["کالا", "تأمین‌کننده", "امتیاز", "موجودی", "قیمت واحد", "جمع", "گارانتی", "ارسال", ""].map((h) => <th key={h} className="px-3 py-2 text-right">{h}</th>)}
            </tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className={cn("border-t", r.id === best && "bg-success-soft/60")}>
                  <td className="px-3 py-3"><Link className="font-semibold text-primary" href={`${base}/${r.id}`}>{r.name}</Link>{r.id === best && <Badge tone="success" className="mr-2">بهترین قیمت</Badge>}</td>
                  <td className="px-3">{r.supplier_name}<span className="block text-xs text-muted-foreground">{r.supplier_city}</span></td>
                  <td className="px-3"><Rating value={r.supplier_rating} /></td>
                  <td className="px-3 tabular-nums">{formatNumber(r.stock)}</td>
                  <td className="px-3 tabular-nums">{r.quote.unit_price ? formatToman(r.quote.unit_price) : "توافقی"}</td>
                  <td className="px-3 font-bold tabular-nums">{r.quote.total ? formatToman(r.quote.total) : "—"}</td>
                  <td className="px-3">{r.warranty_months ? `${formatNumber(r.warranty_months)} ماه` : "—"}</td>
                  <td className="px-3 text-xs">{r.shipping_info || "—"}</td>
                  <td className="px-3"><div className="flex gap-1">
                    <Button size="sm" onClick={() => addToCart(r.id, r.quote.quantity, router)} disabled={!r.quote.unit_price}>خرید</Button>
                    <Button size="sm" variant="ghost" onClick={() => setIds(toggleCompare(r.id))}>حذف</Button>
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
