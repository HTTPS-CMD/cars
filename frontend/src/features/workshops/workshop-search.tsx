"use client";

import { Crosshair, Home, LayoutGrid, Map as MapIcon, Search } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { MapView } from "@/components/maps/map-view";
import { Rating } from "@/components/shared/misc";
import { EmptyState, ErrorState } from "@/components/shared/page";
import { Pagination } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Badge, Card, Skeleton } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { formatNumber, formatToman } from "@/lib/format";
import { cn } from "@/lib/utils";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

export const WORKSHOP_TYPES = [
  ["general", "تعمیرگاه عمومی"], ["oil_change", "مرکز تعویض روغن"], ["electric", "برق خودرو"], ["body", "صافکاری و نقاشی"], ["tire", "خدمات لاستیک"],
  ["battery", "خدمات باتری"], ["transmission", "متخصص گیربکس"], ["diagnostic", "عیب‌یابی تخصصی"], ["ac", "کولر خودرو"], ["service_center", "نمایندگی مجاز"],
];

export function WorkshopSearch({ detailBase, presetTypes, vehicleId, initial }: { detailBase: string; presetTypes?: string; vehicleId?: string; initial?: { list?: any; cats?: any[]; brands?: any[] } }) {
  const sp = useSearchParams();
  const [filters, setFilters] = useState<Record<string, string>>({
    q: sp.get("q") ?? "", category: sp.get("category") ?? "", type: presetTypes ?? sp.get("type") ?? "", city: sp.get("city") ?? "",
    min_rating: "", home_service: "", ordering: "", max_price: "", available_on: "", brand: "", vehicle: vehicleId ?? "",
  });
  const [geo, setGeo] = useState<{ lat: number; lng: number } | null>(null);
  const [radius, setRadius] = useState("15");
  const [view, setView] = useState<"list" | "map">("list");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number | string | null>(null);
  const cats = useApi<any[]>("/services/categories/", undefined, { initialData: initial?.cats ?? undefined });
  const brands = useApi<any[]>("/vehicles/brands/", undefined, { initialData: initial?.brands ?? undefined });
  const params = { ...filters, page, ...(geo ? { lat: geo.lat, lng: geo.lng, radius_km: radius } : {}) };
  const q = useApi<any>("/workshops/", params, { initialData: initial?.list ?? undefined });
  const set = (k: string, v: string) => { setFilters((f) => ({ ...f, [k]: v })); setPage(1); };

  const locate = () => {
    if (!navigator.geolocation) return toast.error("مرورگر شما از موقعیت‌یابی پشتیبانی نمی‌کند.");
    navigator.geolocation.getCurrentPosition(
      (p) => { setGeo({ lat: p.coords.latitude, lng: p.coords.longitude }); toast.success("موقعیت شما دریافت شد؛ نتایج بر اساس فاصله مرتب شد."); },
      () => toast.error("دسترسی به موقعیت مکانی داده نشد."),
      { enableHighAccuracy: false, timeout: 10000 },
    );
  };
  const rows: any[] = q.data?.results ?? [];

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
      <Card className="h-fit p-4 lg:sticky lg:top-24">
        <form className="space-y-3" onSubmit={(e) => e.preventDefault()} aria-label="فیلتر تعمیرگاه‌ها">
          <div className="relative">
            <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input className="pr-9" placeholder="نام تعمیرگاه یا خدمت..." aria-label="جستجو" value={filters.q} onChange={(e) => set("q", e.target.value)} />
          </div>
          <Button type="button" variant="secondary" className="w-full" onClick={locate}><Crosshair /> {geo ? "موقعیت فعلی فعال است" : "نزدیک من"}</Button>
          {geo && (
            <NativeSelect aria-label="شعاع جستجو" value={radius} onChange={(e) => setRadius(e.target.value)}>
              {["3", "5", "10", "15", "25", "50"].map((r) => <option key={r} value={r}>تا {formatNumber(Number(r))} کیلومتر</option>)}
            </NativeSelect>
          )}
          <NativeSelect aria-label="دسته خدمت" value={filters.category} onChange={(e) => set("category", e.target.value)}>
            <option value="">همه خدمات</option>
            {cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </NativeSelect>
          {!presetTypes && (
            <NativeSelect aria-label="نوع تعمیرگاه" value={filters.type} onChange={(e) => set("type", e.target.value)}>
              <option value="">همه انواع</option>
              {WORKSHOP_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </NativeSelect>
          )}
          <NativeSelect aria-label="تخصص برند" value={filters.brand} onChange={(e) => set("brand", e.target.value)}>
            <option value="">همه برندها</option>
            {brands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="حداقل امتیاز" value={filters.min_rating} onChange={(e) => set("min_rating", e.target.value)}>
            <option value="">هر امتیازی</option>
            <option value="4.5">۴٫۵ به بالا</option>
            <option value="4">۴ به بالا</option>
            <option value="3">۳ به بالا</option>
          </NativeSelect>
          <NativeSelect aria-label="سقف قیمت" value={filters.max_price} onChange={(e) => set("max_price", e.target.value)}>
            <option value="">هر قیمتی</option>
            {[500000, 1000000, 3000000].map((v) => <option key={v} value={v}>تا {formatToman(v)}</option>)}
          </NativeSelect>
          <div>
            <label htmlFor="available_on" className="mb-1 block text-xs text-muted-foreground">باز در تاریخ</label>
            <JalaliDateInput id="available_on" value={filters.available_on} onChange={(v) => set("available_on", v)} />
          </div>
          <label className="flex cursor-pointer items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={filters.home_service === "1"} onChange={(e) => set("home_service", e.target.checked ? "1" : "")} />
            <Home className="h-4 w-4 text-muted-foreground" aria-hidden /> خدمات در محل
          </label>
          <NativeSelect aria-label="مرتب‌سازی" value={filters.ordering} onChange={(e) => set("ordering", e.target.value)}>
            <option value="">{geo ? "نزدیک‌ترین" : "پیشنهادی"}</option>
            <option value="rating">بیشترین امتیاز</option>
            <option value="price">کمترین قیمت</option>
          </NativeSelect>
        </form>
      </Card>

      <div className="min-w-0 space-y-4">
        <div className="flex items-center justify-between">
          <p className="text-sm text-muted-foreground">{q.data ? `${formatNumber(q.data.count)} تعمیرگاه یافت شد` : "در حال جستجو..."}</p>
          <div className="flex rounded-lg border bg-card p-1" role="group" aria-label="نوع نمایش">
            <button className={cn("flex cursor-pointer items-center gap-1 rounded-md px-3 py-1.5 text-sm", view === "list" && "bg-primary-soft text-primary")} onClick={() => setView("list")} aria-pressed={view === "list"}><LayoutGrid className="h-4 w-4" /> فهرست</button>
            <button className={cn("flex cursor-pointer items-center gap-1 rounded-md px-3 py-1.5 text-sm", view === "map" && "bg-primary-soft text-primary")} onClick={() => setView("map")} aria-pressed={view === "map"}><MapIcon className="h-4 w-4" /> نقشه</button>
          </div>
        </div>
        {view === "map" && (
          <MapView height={380} center={geo} selectedId={selected} onSelect={setSelected}
            markers={rows.map((w) => ({ id: w.id, lat: w.lat, lng: w.lng, label: w.name, active: selected === w.id }))} />
        )}
        {q.isLoading ? (
          <div className="grid gap-4 sm:grid-cols-2">{Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-44 rounded-xl" />)}</div>
        ) : q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : rows.length === 0 ? (
          <Card><EmptyState title="تعمیرگاهی با این مشخصات پیدا نشد" description="فیلترها را تغییر دهید یا شعاع جستجو را بیشتر کنید." /></Card>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {rows.map((w) => (
              <Link key={w.id} href={`${detailBase}/${encodeURIComponent(w.slug)}`} onMouseEnter={() => setSelected(w.id)}
                className={cn("group rounded-xl border bg-card p-4 shadow-card transition-all hover:-translate-y-0.5 hover:shadow-lift", selected === w.id && "ring-2 ring-primary/40")}>
                <div className="flex items-start gap-3">
                  <div className="relative grid h-14 w-14 shrink-0 place-items-center overflow-hidden rounded-xl bg-primary-soft text-lg font-black text-primary">
                    {w.logo ? <img src={w.logo} alt="" className="absolute inset-0 h-full w-full object-cover" /> : w.name[0]}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="truncate font-bold group-hover:text-primary">{w.name}</h2>
                      {w.is_featured && <Badge tone="accent">ویژه</Badge>}
                    </div>
                    <p className="mt-0.5 text-xs text-muted-foreground">{w.type_display} · {w.city}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                      <Rating value={w.rating_avg} count={w.rating_count} />
                      {w.distance_km !== undefined && <Badge tone="primary">{formatNumber(w.distance_km)} کیلومتر</Badge>}
                      {w.home_service && <Badge tone="success">خدمات در محل</Badge>}
                      {w.auto_confirm_bookings && <Badge>تأیید فوری</Badge>}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {w.specializations?.slice(0, 4).map((s: string) => <span key={s} className="rounded-md bg-muted px-2 py-0.5 text-[11px]">{s}</span>)}
                </div>
                <div className="mt-3 flex items-center justify-between border-t pt-3 text-sm">
                  <span className="text-muted-foreground">شروع قیمت</span>
                  <span className="font-bold tabular-nums">{w.min_price ? formatToman(w.min_price) : "تماس بگیرید"}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
        {q.data && <Card><Pagination page={page} count={q.data.count} onChange={setPage} /></Card>}
      </div>
    </div>
  );
}
