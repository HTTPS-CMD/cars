"use client";

import { AlertTriangle, Boxes, Download, FileSpreadsheet, Inbox, Package, PackageCheck, PackageSearch, Plus, RefreshCcw, ShoppingCart, Truck, Undo2, Users, Wallet } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { TrendChart } from "@/components/charts/charts";
import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { Money } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { OrderTimeline } from "@/features/finance/buyer";
import { useApi } from "@/hooks/use-api";
import { api, del, download, post, toFormData } from "@/lib/api";
import { formatNumber, formatToman, jDate, jDateTime } from "@/lib/format";

import { MovementsTable } from "./mechanic-biz";
import { ActionButton, FormDialogButton, LinkButton, ListPage, StatsGrid, bool, date, dateTime, money, status } from "./kit";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

/* ------------------------------------------------------------------ dashboard */

export function SupplierDashboard() {
  return (
    <>
      <PageHeader title="داشبورد تأمین‌کننده" description="فروش، سفارش‌ها و وضعیت انبار" actions={<LinkButton href="/supplier/products" size="default" variant="default"><Plus /> کالای جدید</LinkButton>} />
      <StatsGrid endpoint="/suppliers/me/dashboard/" stats={[
        { label: "فروش امروز", value: (d) => formatToman(d.today_sales), icon: Wallet, tone: "success" },
        { label: "فروش این ماه", value: (d) => formatToman(d.month_revenue), icon: Wallet, hint: (d) => `کل: ${formatToman(d.total_sales)}` },
        { label: "سفارش‌های جدید", value: (d) => formatNumber(d.new_orders), icon: Inbox, tone: "warning", href: "/supplier/orders" },
        { label: "در حال آماده‌سازی", value: (d) => formatNumber(d.pending_orders), icon: PackageCheck, tone: "accent", href: "/supplier/orders" },
        { label: "ارسال‌شده", value: (d) => formatNumber(d.shipped_orders), icon: Truck, href: "/supplier/shipments" },
        { label: "استعلام‌های باز", value: (d) => formatNumber(d.pending_rfqs), icon: PackageSearch, tone: "warning", href: "/supplier/rfqs" },
        { label: "کالاهای کم‌موجودی", value: (d) => formatNumber(d.low_stock), icon: AlertTriangle, tone: "danger", href: "/supplier/inventory", hint: (d) => `ناموجود: ${formatNumber(d.out_of_stock)}` },
        { label: "مرجوعی‌های باز", value: (d) => formatNumber(d.returns), icon: Undo2, tone: "danger", href: "/supplier/returns" },
      ]}>
        {(d) => (
          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2"><CardHeader><CardTitle>فروش ۳۰ روز اخیر</CardTitle></CardHeader><CardContent><TrendChart data={d.sales_series} name="فروش" /></CardContent></Card>
            <Card><CardHeader><CardTitle>پرفروش‌ترین کالاها</CardTitle></CardHeader><ul className="divide-y">{d.top_products.length === 0 ? <li><EmptyState title="هنوز فروشی ثبت نشده" /></li> : d.top_products.map((p: any, i: number) => (<li key={p.product_id ?? i} className="flex items-center justify-between gap-3 p-3 text-sm"><span className="min-w-0 truncate"><b className="ml-2 text-muted-foreground">{formatNumber(i + 1)}</b>{p.name}</span><Money value={p.revenue} /></li>))}</ul></Card>
          </div>
        )}
      </StatsGrid>
    </>
  );
}

/* ------------------------------------------------------------------ products */

const PRODUCT_FIELDS: FieldDef[] = [
  { name: "name", label: "نام کالا", required: true, full: true }, { name: "sku", label: "کد کالا (SKU)", required: true }, { name: "manufacturer_part_number", label: "کد فنی سازنده" },
  { name: "oem_code", label: "کد OEM" }, { name: "barcode", label: "بارکد" },
  { name: "category", label: "دسته", type: "select", required: true, source: { endpoint: "/products/categories/", label: "name" } },
  { name: "brand", label: "برند", type: "select", source: { endpoint: "/products/brands/", label: "name" } }, { name: "manufacturer", label: "سازنده" },
  { name: "base_price", label: "قیمت پایه", type: "money", required: true }, { name: "promo_price", label: "قیمت ویژه", type: "money" },
  { name: "promo_starts_at", label: "شروع قیمت ویژه", type: "datetime" }, { name: "promo_ends_at", label: "پایان قیمت ویژه", type: "datetime" },
  { name: "min_order_qty", label: "حداقل تعداد سفارش", type: "number", defaultValue: 1 }, { name: "warranty_months", label: "گارانتی (ماه)", type: "number", defaultValue: 0 },
  { name: "condition", label: "وضعیت کالا", type: "select", defaultValue: "new", options: [{ value: "new", label: "نو" }, { value: "used", label: "کارکرده" }, { value: "refurbished", label: "بازسازی‌شده" }] },
  { name: "unit", label: "واحد", type: "select", defaultValue: "piece", options: [{ value: "piece", label: "عدد" }, { value: "set", label: "دست" }, { value: "liter", label: "لیتر" }, { value: "box", label: "کارتن" }] },
  { name: "country_of_origin", label: "کشور سازنده" }, { name: "weight_grams", label: "وزن (گرم)", type: "number" },
  { name: "status", label: "وضعیت انتشار", type: "select", defaultValue: "draft", options: [{ value: "draft", label: "پیش‌نویس" }, { value: "active", label: "فعال" }, { value: "inactive", label: "غیرفعال" }] },
  { name: "warranty_terms", label: "شرایط گارانتی", type: "textarea" }, { name: "shipping_info", label: "اطلاعات ارسال", type: "textarea" }, { name: "description", label: "توضیحات", type: "textarea" },
];

export function SupplierProducts() {
  return (
    <>
      <PageHeader title="کالاها" description="کاتالوگ محصولات؛ کالاهای فعال پس از بررسی در بازار نمایش داده می‌شوند." actions={<>
        <Button variant="outline" onClick={() => download("/products/supplier/export/", "products.xlsx").catch((e) => toast.error(e.message))}><Download /> خروجی اکسل</Button>
        <LinkButton href="/supplier/import"><FileSpreadsheet /> ورود گروهی</LinkButton></>} />
      <ResourceList<any> endpoint="/products/supplier/" fields={PRODUCT_FIELDS} createTitle="کالای جدید" searchPlaceholder="نام، SKU یا کد فنی..."
        filters={[{ name: "status", label: "وضعیت", options: [{ value: "draft", label: "پیش‌نویس" }, { value: "pending_review", label: "در انتظار بررسی" }, { value: "active", label: "فعال" }, { value: "inactive", label: "غیرفعال" }, { value: "rejected", label: "رد شده" }] }]}
        transformInitial={(r) => r}
        columns={[{ key: "name", header: "کالا", render: (r: any) => <span className="flex items-center gap-2">{r.image && <img src={r.image} alt="" className="h-9 w-9 rounded object-cover" />}<span><b>{r.name}</b><span className="ltr block text-xs text-muted-foreground">{r.sku}</span></span></span> },
          { key: "category_name", header: "دسته", hideOnMobile: true }, money("base_price", "قیمت پایه"), { key: "stock", header: "موجودی", render: (r: any) => formatNumber(r.stock) }, status()]}
        rowActions={(r, refresh) => <>
          <FormDialogButton label="تصویر" title={`افزودن تصویر — ${r.name}`} path={`/products/supplier/${r.id}/images/`} onDone={refresh}
            fields={[{ name: "image", label: "تصویر", type: "image", required: true }, { name: "is_primary", label: "تصویر اصلی", type: "switch" }]} />
          <ActionButton label="تکثیر" path={`/products/supplier/${r.id}/duplicate/`} body={{}} onDone={refresh} success="کالا تکثیر شد." />
          {r.status !== "inactive" && <ActionButton label="غیرفعال" confirm="کالا غیرفعال شود؟" path={`/products/supplier/${r.id}/deactivate/`} body={{}} onDone={refresh} />}
        </>} canDelete />
    </>
  );
}

export function SupplierImport() {
  const [file, setFile] = useState<File | null>(null);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const run = async (dry: boolean) => {
    if (!file) return;
    setBusy(true);
    try {
      const r = await api("/products/supplier/import/", { method: "POST", body: toFormData({ file, dry_run: dry ? "1" : "0" }) });
      setRes({ ...r, dry });
      toast.success(dry ? "بررسی انجام شد." : "ورود گروهی انجام شد.");
    } catch (e: any) {
      toast.error(e.message);
      setRes(null);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageHeader title="ورود گروهی کالا (اکسل)" description="ابتدا فایل را «بررسی» کنید؛ ورود فقط در صورت نبود خطا انجام می‌شود." actions={<Button variant="outline" onClick={() => download("/products/supplier/import-template/", "template.xlsx").catch((e) => toast.error(e.message))}><Download /> دانلود قالب</Button>} />
      <Card className="max-w-2xl"><CardContent className="space-y-4">
        <div><Label htmlFor="xl">فایل xlsx (حداکثر ۵ مگابایت)</Label><Input id="xl" type="file" accept=".xlsx" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setRes(null); }} /></div>
        <div className="flex gap-2"><Button variant="outline" disabled={!file} loading={busy} onClick={() => run(true)}>بررسی فایل</Button><Button disabled={!file} loading={busy} onClick={() => run(false)}>ورود کالاها</Button></div>
        {res && (
          <div className="rounded-lg border p-3 text-sm">
            <p className="font-semibold">{res.dry ? "نتیجه بررسی" : "نتیجه ورود"}</p>
            <KeyValue cols={1} items={Object.entries(res).filter(([k, v]) => k !== "errors" && k !== "dry" && typeof v !== "object").map(([k, v]) => [IMPORT_FA[k] ?? k, String(v)] as [string, string])} />
            {Array.isArray(res.errors) && res.errors.length > 0 && <ul className="mt-2 list-disc space-y-1 pr-5 text-destructive">{res.errors.slice(0, 50).map((e: any, i: number) => <li key={i}>{typeof e === "string" ? e : `ردیف ${e.row}: ${e.message ?? e.error ?? JSON.stringify(e)}`}</li>)}</ul>}
          </div>
        )}
      </CardContent></Card>
    </>
  );
}
const IMPORT_FA: Record<string, string> = { created: "ایجادشده", updated: "به‌روزشده", total: "کل ردیف‌ها", rows: "ردیف‌ها", skipped: "ردشده", error_count: "تعداد خطا" };

export function SupplierCompatibility() {
  const [pid, setPid] = useState("");
  const products = useApi<any>("/products/supplier/", { page_size: 200 });
  const compat = useApi<any>(pid ? `/products/supplier/${pid}/compatibilities/` : null);
  const rows: any[] = Array.isArray(compat.data) ? compat.data : compat.data?.results ?? [];
  const fields: FieldDef[] = [
    { name: "brand", label: "برند خودرو", type: "select", required: true, source: { endpoint: "/vehicles/brands/", label: "name" } },
    { name: "model", label: "مدل", type: "select", source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name ?? ""} ${r.name}`.trim() } },
    { name: "generation", label: "نسل", type: "select", source: { endpoint: "/vehicles/generations/", label: (r: any) => r.name } },
    { name: "year_from", label: "از سال", type: "number" }, { name: "year_to", label: "تا سال", type: "number" }, { name: "notes", label: "توضیح", type: "textarea" },
  ];
  return (
    <>
      <PageHeader title="سازگاری با خودرو" description="مشخص کنید هر کالا با کدام خودروها سازگار است." />
      <Card className="mb-6"><CardContent className="max-w-md"><Label htmlFor="cp">کالا</Label>
        <NativeSelect id="cp" value={pid} onChange={(e) => setPid(e.target.value)}><option value="">انتخاب کنید</option>{(products.data?.results ?? []).map((p: any) => <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>)}</NativeSelect></CardContent></Card>
      {pid && (
        <Card><CardHeader><CardTitle>خودروهای سازگار</CardTitle><FormDialogButton label="افزودن" icon={<Plus />} title="افزودن سازگاری" fields={fields} path={`/products/supplier/${pid}/compatibilities/`} onDone={() => compat.refetch()}
          transform={(b) => ({ ...b, brand: Number(b.brand), model: b.model ? Number(b.model) : null, generation: b.generation ? Number(b.generation) : null })} /></CardHeader>
          <DataTable loading={compat.isLoading} rows={rows} actions={(r: any) => <ActionButton label="حذف" variant="ghost" method="DELETE" confirm="حذف شود؟" path={`/products/supplier/${pid}/compatibilities/${r.id}/`} onDone={() => compat.refetch()} />}
            columns={[{ key: "brand_name", header: "برند" }, { key: "model_name", header: "مدل", render: (r: any) => r.model_name || "همه" }, { key: "generation_name", header: "نسل", hideOnMobile: true, render: (r: any) => r.generation_name || "—" },
              { key: "years", header: "سال", render: (r: any) => (r.year_from || r.year_to ? `${r.year_from ?? "…"} تا ${r.year_to ?? "…"}` : "همه") }, bool("is_verified", "تأیید", "تأییدشده", "بررسی نشده")]} /></Card>
      )}
    </>
  );
}

export function SupplierPricing() {
  const [pid, setPid] = useState("");
  const products = useApi<any>("/products/supplier/", { page_size: 200 });
  const product = useApi<any>(pid ? `/products/supplier/${pid}/` : null);
  const [tiers, setTiers] = useState<any[] | null>(null);
  const cur = tiers ?? product.data?.tiers ?? [];
  const upd = (i: number, k: string, v: any) => setTiers(cur.map((t: any, j: number) => (j === i ? { ...t, [k]: v } : t)));
  return (
    <>
      <PageHeader title="قیمت‌گذاری" description="قیمت پله‌ای بر اساس تعداد و قیمت اختصاصی برای مشتریان" />
      <div className="space-y-6">
        <Card><CardHeader><CardTitle>قیمت پله‌ای</CardTitle></CardHeader><CardContent className="space-y-4">
          <div className="max-w-md"><Label htmlFor="pp">کالا</Label><NativeSelect id="pp" value={pid} onChange={(e) => { setPid(e.target.value); setTiers(null); }}><option value="">انتخاب کنید</option>{(products.data?.results ?? []).map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</NativeSelect></div>
          {pid && product.data && (
            <>
              <p className="text-sm text-muted-foreground">قیمت پایه: {formatToman(product.data.base_price)}</p>
              {cur.map((t: any, i: number) => (
                <div key={i} className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <Input aria-label="از تعداد" placeholder="از تعداد" dir="ltr" value={t.min_quantity ?? ""} onChange={(e) => upd(i, "min_quantity", Number(e.target.value))} />
                  <Input aria-label="تا تعداد" placeholder="تا تعداد (خالی=بدون سقف)" dir="ltr" value={t.max_quantity ?? ""} onChange={(e) => upd(i, "max_quantity", e.target.value === "" ? null : Number(e.target.value))} />
                  <Input aria-label="قیمت واحد" placeholder="قیمت واحد" dir="ltr" value={t.unit_price ?? ""} onChange={(e) => upd(i, "unit_price", Number(e.target.value))} />
                  <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={!!t.is_negotiable} onChange={(e) => upd(i, "is_negotiable", e.target.checked)} /> توافقی</label>
                  <Button variant="ghost" size="sm" onClick={() => setTiers(cur.filter((_: any, j: number) => j !== i))}>حذف</Button>
                </div>))}
              <div className="flex gap-2"><Button variant="outline" size="sm" onClick={() => setTiers([...cur, { min_quantity: 1, max_quantity: null, unit_price: product.data.base_price, is_negotiable: false }])}><Plus /> پله جدید</Button>
                <Button size="sm" disabled={tiers === null} onClick={() => api(`/products/supplier/${pid}/`, { method: "PATCH", body: { tiers: cur.map((t: any) => ({ min_quantity: t.min_quantity, max_quantity: t.max_quantity, unit_price: t.unit_price ?? 0, is_negotiable: !!t.is_negotiable })) } }).then(() => { toast.success("قیمت‌ها ذخیره شد."); setTiers(null); product.refetch(); }).catch((e) => toast.error(e.message))}>ذخیره پله‌ها</Button></div>
            </>)}
        </CardContent></Card>
        <ResourceList<any> title="قیمت اختصاصی مشتریان" endpoint="/products/supplier/customer-prices/" searchable={false} createTitle="قیمت اختصاصی جدید" canDelete
          fields={[{ name: "product", label: "کالا", type: "select", required: true, source: { endpoint: "/products/supplier/", label: "name" } }, { name: "buyer_phone", label: "موبایل خریدار", type: "phone", required: true }, { name: "unit_price", label: "قیمت واحد", type: "money", required: true }, { name: "valid_until", label: "اعتبار تا", type: "date" }, { name: "note", label: "توضیح" }]}
          columns={[{ key: "product_name", header: "کالا" }, { key: "buyer_name", header: "خریدار" }, money("unit_price", "قیمت"), date("valid_until", "اعتبار", true)]} />
      </div>
    </>
  );
}

export function SupplierCategories() {
  return (
    <>
      <PageHeader title="دسته‌ها و برندها" description="دسته‌بندی‌ها و برندهای کالا توسط مدیریت پلتفرم نگهداری می‌شود. درخواست افزودن مورد جدید را از بخش پشتیبانی ثبت کنید." />
      <Tabs defaultValue="c"><TabsList><TabsTrigger value="c">دسته‌ها</TabsTrigger><TabsTrigger value="b">برندها</TabsTrigger></TabsList>
        <TabsContent value="c"><ResourceList<any> endpoint="/products/categories/" columns={[{ key: "name", header: "نام" }, { key: "parent_name", header: "والد", render: (r: any) => r.parent_name || "—" }, { key: "products_count", header: "تعداد کالا", render: (r: any) => formatNumber(r.products_count) }]} /></TabsContent>
        <TabsContent value="b"><ResourceList<any> endpoint="/products/brands/" columns={[{ key: "name", header: "نام" }, { key: "name_en", header: "نام لاتین", render: (r: any) => <span className="ltr">{r.name_en}</span> }, { key: "country", header: "کشور" }, { key: "products_count", header: "تعداد کالا", render: (r: any) => formatNumber(r.products_count) }]} /></TabsContent>
      </Tabs>
    </>
  );
}

/* ------------------------------------------------------------------ inventory */

export function SupplierInventory() {
  const val = useApi<any>("/inventory/supplier/valuation/");
  const opFields = (kind: string): FieldDef[] => [
    { name: "product", label: "کالا", type: "select", required: true, source: { endpoint: "/products/supplier/", label: (r: any) => `${r.name} (${r.sku})` } },
    { name: "warehouse", label: kind === "transfer" ? "انبار مبدأ" : "انبار", type: "select", required: true, source: { endpoint: "/suppliers/me/warehouses/", label: "name" } },
    ...(kind === "transfer" ? [{ name: "to_warehouse", label: "انبار مقصد", type: "select", required: true, source: { endpoint: "/suppliers/me/warehouses/", label: "name" } } as FieldDef] : []),
    { name: "quantity", label: kind === "adjust" ? "موجودی جدید" : "تعداد", type: "number", required: true },
    ...(kind === "receive" ? [{ name: "unit_cost", label: "قیمت خرید واحد", type: "money" } as FieldDef] : []), { name: "reference", label: "مرجع" }, { name: "note", label: "توضیح", required: kind === "adjust" },
  ];
  const [tab, setTab] = useState("stock");
  return (
    <>
      <PageHeader title="موجودی" description={val.data ? `ارزش کل موجودی: ${formatToman(val.data.total_value ?? 0)}` : undefined} actions={<>
        {(["receive", "issue", "adjust", "transfer"] as const).map((k) => (
          <FormDialogButton key={k} label={({ receive: "ورود کالا", issue: "خروج", adjust: "اصلاح", transfer: "انتقال" })[k]} title={({ receive: "ورود کالا به انبار", issue: "خروج کالا", adjust: "اصلاح موجودی", transfer: "انتقال بین انبارها" })[k]}
            path={`/inventory/supplier/${k}/`} fields={opFields(k)} transform={(b) => ({ ...b, product: Number(b.product), warehouse: Number(b.warehouse), ...(b.to_warehouse ? { to_warehouse: Number(b.to_warehouse) } : {}), unit_cost: b.unit_cost || 0 })} onDone={() => { val.refetch(); setTab((t) => t); }} />))}</>} />
      <Tabs value={tab} onValueChange={setTab}><TabsList><TabsTrigger value="stock">موجودی</TabsTrigger><TabsTrigger value="moves">گردش کالا</TabsTrigger></TabsList>
        <TabsContent value="stock"><ResourceList<any> endpoint="/inventory/supplier/" searchPlaceholder="نام یا SKU..." editFields={[{ name: "low_stock_threshold", label: "آستانه هشدار کم‌موجودی", type: "number" }]} canEdit
          columns={[{ key: "product_name", header: "کالا", render: (r: any) => <><b>{r.product_name}</b><span className="ltr block text-xs text-muted-foreground">{r.sku}</span></> }, { key: "warehouse_name", header: "انبار" },
            { key: "quantity", header: "موجودی", render: (r: any) => formatNumber(r.quantity) }, { key: "reserved", header: "رزرو", render: (r: any) => formatNumber(r.reserved) },
            { key: "available", header: "قابل فروش", render: (r: any) => <span className="flex items-center gap-1.5">{formatNumber(r.available)}{r.is_low && <StatusBadge status="overdue" label="کم" />}</span> }, money("avg_cost", "میانگین خرید"), money("value", "ارزش")]} /></TabsContent>
        <TabsContent value="moves"><MovementsTable endpoint="/inventory/supplier/movements/" /></TabsContent>
      </Tabs>
    </>
  );
}

export function SupplierMovements() {
  return <><PageHeader title="گردش کالا" /><MovementsTable endpoint="/inventory/supplier/movements/" /></>;
}

export function SupplierWarehouses() {
  return (
    <ListPage<any> title="انبارها" endpoint="/suppliers/me/warehouses/" searchable={false} createTitle="انبار جدید" canDelete
      fields={[{ name: "name", label: "نام انبار", required: true }, { name: "code", label: "کد" }, { name: "city", label: "شهر" }, { name: "address", label: "نشانی" }, { name: "manager_phone", label: "موبایل مسئول", type: "phone" },
        { name: "lat", label: "عرض جغرافیایی", type: "number" }, { name: "lng", label: "طول جغرافیایی", type: "number" }, { name: "is_main", label: "انبار اصلی", type: "switch" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }]}
      columns={[{ key: "name", header: "نام" }, { key: "code", header: "کد", render: (r: any) => <span className="ltr">{r.code || "—"}</span> }, { key: "city", header: "شهر" }, bool("is_main", "نوع", "اصلی", "فرعی"), bool("is_active", "وضعیت")]} />
  );
}

/* ------------------------------------------------------------------ orders */

const ORDER_FILTER = [{ name: "status", label: "وضعیت", options: [["awaiting_confirmation", "در انتظار تأیید"], ["confirmed", "تأیید شده"], ["preparing", "در حال آماده‌سازی"], ["ready_to_ship", "آماده ارسال"], ["shipped", "ارسال شده"], ["in_transit", "در مسیر"], ["delivered", "تحویل شده"], ["cancelled", "لغو شده"], ["return_requested", "درخواست مرجوعی"]].map(([value, label]) => ({ value, label })) },
  { name: "payment_status", label: "پرداخت", options: [{ value: "unpaid", label: "پرداخت نشده" }, { value: "paid", label: "پرداخت شده" }, { value: "partially_paid", label: "پرداخت ناقص" }] }];

export function SupplierOrders({ params, title = "سفارش‌ها" }: { params?: Record<string, any>; title?: string }) {
  return (
    <ListPage<any> title={title} endpoint="/orders/supplier/" params={params} filters={params?.status ? undefined : ORDER_FILTER} searchPlaceholder="شماره سفارش یا خریدار..." rowHref={(r) => `/supplier/orders/${r.id}`}
      columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "buyer", header: "خریدار", render: (r: any) => r.buyer_workshop_name || r.buyer_name }, money("total", "مبلغ"),
        { key: "payment_status", header: "پرداخت", hideOnMobile: true, render: (r: any) => <StatusBadge status={r.payment_status} label={r.payment_status_display ?? r.payment_status} /> }, status(), dateTime("created_at", "تاریخ", true)]} />
  );
}

export function SupplierShipments() {
  const q = useApi<any>("/orders/supplier/", { page_size: 100 });
  const rows = (q.data?.results ?? []).filter((o: any) => ["ready_to_ship", "shipped", "in_transit"].includes(o.status));
  return (
    <>
      <PageHeader title="ارسال‌ها" description="سفارش‌های آماده ارسال و در مسیر. ثبت مرسوله از صفحه هر سفارش انجام می‌شود." />
      <Card>{q.error ? <ErrorState message={(q.error as Error).message} /> : (
        <DataTable loading={q.isLoading} rows={rows} rowHref={(r: any) => `/supplier/orders/${r.id}`} empty={<EmptyState icon={Truck} title="مرسوله‌ای در جریان نیست" />}
          columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "buyer", header: "خریدار", render: (r: any) => r.buyer_workshop_name || r.buyer_name }, money("total", "مبلغ"), status()]} />)}</Card>
    </>
  );
}

const NEXT: Record<string, [string, string][]> = {
  awaiting_confirmation: [["confirmed", "تأیید سفارش"]], confirmed: [["preparing", "شروع آماده‌سازی"]], preparing: [["ready_to_ship", "آماده ارسال"]], shipped: [["in_transit", "در مسیر"], ["delivered", "تحویل شد"]], in_transit: [["delivered", "تحویل شد"]],
};

export function SupplierOrderDetail({ id }: { id: string }) {
  const q = useApi<any>(`/orders/supplier/${id}/`);
  const [note, setNote] = useState<string | null>(null);
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const o = q.data;
  const base = `/orders/supplier/${o.id}`;
  const done = () => q.refetch();
  const canShip = ["confirmed", "preparing", "ready_to_ship", "shipped", "in_transit"].includes(o.status) && o.items.some((i: any) => i.shipped_quantity < i.quantity);
  return (
    <>
      <PageHeader title={`سفارش ${o.number}`} back="/supplier/orders" description={`${o.buyer_workshop_name || o.buyer?.full_name} · ${jDateTime(o.created_at)}`} actions={<><StatusBadge status={o.status} label={o.status_display} /><StatusBadge status={o.payment_status} label={o.payment_status_display} /></>} />
      <Card className="mb-6"><CardHeader><CardTitle>عملیات</CardTitle></CardHeader><CardContent className="flex flex-wrap gap-2">
        {(NEXT[o.status] ?? []).map(([s, l]) => <ActionButton key={s} label={l} variant={s === "confirmed" ? "success" : "outline"} path={`${base}/transition/`} body={{ status: s }} onDone={done} success="وضعیت به‌روز شد." />)}
        {["awaiting_confirmation", "confirmed", "preparing", "ready_to_ship"].includes(o.status) && <ActionButton label={o.status === "awaiting_confirmation" ? "رد سفارش" : "لغو سفارش"} reason="required" confirm="دلیل رد/لغو سفارش" path={`${base}/transition/`} body={(reason: string) => ({ status: "cancelled", reason })} onDone={done} />}
        {canShip && <FormDialogButton label="ثبت مرسوله" icon={<Truck />} variant="default" title="ثبت مرسوله (اقلام باقی‌مانده)" path={`${base}/ship/`} onDone={done} success="مرسوله ثبت شد."
          fields={[{ name: "carrier", label: "شرکت حمل", required: true }, { name: "tracking_number", label: "کد رهگیری" }, { name: "method", label: "روش ارسال" }, { name: "cost", label: "هزینه حمل", type: "money", defaultValue: 0 }, { name: "note", label: "توضیح", type: "textarea" }]} />}
        {o.status === "ready_to_ship" || o.status === "preparing" ? <ActionButton label="لغو باقی‌مانده" confirm="اقلام ارسال‌نشده لغو شوند؟" path={`${base}/cancel-remaining/`} body={{}} onDone={done} /> : null}
      </CardContent></Card>
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>اقلام</CardTitle></CardHeader>
            <DataTable rows={o.items} columns={[{ key: "product_name", header: "کالا", render: (r: any) => <>{r.product_name}<span className="ltr block text-xs text-muted-foreground">{r.sku}</span></> }, { key: "quantity", header: "تعداد", render: (r: any) => formatNumber(r.quantity) },
              { key: "shipped_quantity", header: "ارسال‌شده", render: (r: any) => formatNumber(r.shipped_quantity) }, money("unit_price", "قیمت واحد"), money("total", "جمع")]} />
            <div className="space-y-1 border-t p-4 text-sm"><p className="flex justify-between"><span>جمع اقلام</span><Money value={o.subtotal} /></p><p className="flex justify-between"><span>تخفیف</span><Money value={o.discount} /></p><p className="flex justify-between"><span>هزینه ارسال</span><Money value={o.shipping_cost} /></p>
              <p className="flex justify-between"><span>کارمزد پلتفرم</span><Money value={o.commission_amount} /></p><p className="flex justify-between border-t pt-1 font-bold"><span>مجموع</span><Money value={o.total} /></p></div></Card>
          {o.shipments?.length > 0 && <Card><CardHeader><CardTitle>مرسوله‌ها</CardTitle></CardHeader><CardContent className="space-y-3">{o.shipments.map((s: any) => (
            <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm"><span>{s.carrier} {s.tracking_number && <span className="ltr text-xs text-muted-foreground">#{s.tracking_number}</span>}</span><span className="flex items-center gap-2"><StatusBadge status={s.status} label={s.status_display} />
              {s.status === "shipped" && <ActionButton label="در مسیر" size="xs" path={`${base}/shipments/${s.id}/status/`} body={{ status: "in_transit" }} onDone={done} />}{["shipped", "in_transit"].includes(s.status) && <ActionButton label="تحویل شد" size="xs" path={`${base}/shipments/${s.id}/status/`} body={{ status: "delivered" }} onDone={done} />}</span></div>))}</CardContent></Card>}
        </div>
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>گیرنده</CardTitle></CardHeader><CardContent><KeyValue cols={1} items={[["نام", o.recipient_name || "—"], ["موبایل", <span key="p" className="ltr">{o.recipient_phone || "—"}</span>], ["شهر", o.shipping_city || "—"], ["نشانی", o.shipping_address || "—"], ["یادداشت خریدار", o.buyer_note || "—"]]} /></CardContent></Card>
          <Card><CardHeader><CardTitle>یادداشت تأمین‌کننده</CardTitle></CardHeader><CardContent className="space-y-2"><textarea aria-label="یادداشت" className="min-h-20 w-full rounded-lg border bg-card p-2 text-sm" value={note ?? o.supplier_note ?? ""} onChange={(e) => setNote(e.target.value)} />
            <Button size="sm" variant="outline" disabled={note === null} onClick={() => api(`${base}/note/`, { method: "PATCH", body: { note, supplier_note: note } }).then(() => { toast.success("ذخیره شد."); done(); }).catch((e) => toast.error(e.message))}>ذخیره</Button></CardContent></Card>
          <Card><CardHeader><CardTitle>روند سفارش</CardTitle></CardHeader><CardContent><OrderTimeline history={(o.history ?? []).map((h: any) => ({ ...h, note: h.note || h.to_status }))} /></CardContent></Card>
        </div>
      </div>
    </>
  );
}

export function SupplierReturns() {
  return (
    <ListPage<any> title="مرجوعی‌ها" endpoint="/orders/supplier/returns/" searchable={false}
      columns={[{ key: "order_number", header: "سفارش", render: (r: any) => <span className="ltr">{r.order_number}</span> }, { key: "product_name", header: "کالا" }, { key: "quantity", header: "تعداد", render: (r: any) => formatNumber(r.quantity) }, { key: "reason", header: "دلیل", hideOnMobile: true }, status()]}
      rowActions={(r, refresh) => <>
        {r.status === "requested" && <><ActionButton label="تأیید" variant="success" path={`/orders/supplier/returns/${r.id}/process/`} body={{ action: "approve" }} onDone={refresh} />
          <ActionButton label="رد" reason="required" confirm="رد مرجوعی" path={`/orders/supplier/returns/${r.id}/process/`} body={(note: string) => ({ action: "reject", note })} onDone={refresh} /></>}
        {r.status === "approved" && <ActionButton label="دریافت کالا" confirm="کالای مرجوعی دریافت شد؟" path={`/orders/supplier/returns/${r.id}/process/`} body={{ action: "receive" }} onDone={refresh} />}
      </>} />
  );
}

/* ------------------------------------------------------------------ RFQ (supplier side) */

export function SupplierRfqs() {
  return (
    <ListPage<any> title="درخواست‌های استعلام" description="استعلام‌های ارسال‌شده برای شما؛ قبل از مهلت پیشنهاد دهید." endpoint="/rfqs/supplier/" rowHref={(r) => `/supplier/rfqs/${r.id}`}
      columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "title", header: "عنوان" }, { key: "workshop_name", header: "تعمیرگاه", hideOnMobile: true }, dateTime("response_deadline", "مهلت پاسخ"),
        { key: "my", header: "پیشنهاد من", render: (r: any) => (r.my_quotation ? <StatusBadge status={r.my_quotation.status} label={r.my_quotation.status_display} /> : "—") }, status()]} />
  );
}

export function SupplierRfqDetail({ id }: { id: string }) {
  const q = useApi<any>(`/rfqs/supplier/${id}/`);
  const [rows, setRows] = useState<Record<number, { unit_price: string; available_quantity: string }>>({});
  const [meta, setMeta] = useState({ delivery_cost: "0", delivery_days: "2", valid_until: "", notes: "" });
  const [busy, setBusy] = useState(false);
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const r = q.data;
  const mine = r.my_quotation;
  const submit = async () => {
    const items = r.items.map((i: any) => ({ rfq_item_id: i.id, unit_price: Number(rows[i.id]?.unit_price || 0), available_quantity: Number(rows[i.id]?.available_quantity ?? i.quantity), product: i.product ?? null })).filter((i: any) => i.unit_price > 0);
    if (!items.length || !meta.valid_until) { toast.error("قیمت حداقل یک قلم و تاریخ اعتبار الزامی است."); return; }
    setBusy(true);
    try {
      await post(`/rfqs/supplier/${r.id}/quote/`, { items, delivery_cost: Number(meta.delivery_cost) || 0, delivery_days: Number(meta.delivery_days) || 1, valid_until: new Date(meta.valid_until).toISOString(), notes: meta.notes });
      toast.success("پیشنهاد شما ارسال شد.");
      q.refetch();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageHeader title={r.title} back="/supplier/rfqs" description={`${r.number} · ${r.workshop_name} (${r.workshop_city}) · مهلت: ${jDateTime(r.response_deadline)}`} actions={<StatusBadge status={r.status} label={r.status_display} />} />
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <Card><CardHeader><CardTitle>{mine ? "پیشنهاد ارسال‌شده" : "ارسال پیشنهاد"}</CardTitle></CardHeader><CardContent className="space-y-4">
          {r.items.map((i: any) => (
            <div key={i.id} className="grid items-center gap-2 border-b border-dashed pb-3 sm:grid-cols-[1fr_120px_120px]">
              <p className="text-sm"><b>{i.product_name || i.description}</b><span className="block text-xs text-muted-foreground">{i.part_number ? `کد: ${i.part_number} · ` : ""}تعداد: {formatNumber(i.quantity)}</span></p>
              {mine ? (() => { const qi = mine.items.find((x: any) => x.rfq_item === i.id); return qi ? <><span className="text-sm"><Money value={qi.unit_price} /></span><span className="text-xs">موجود: {formatNumber(qi.available_quantity)}</span></> : <span className="text-xs text-muted-foreground">بدون پیشنهاد</span>; })() : <>
                <Input aria-label="قیمت واحد" placeholder="قیمت واحد" dir="ltr" value={rows[i.id]?.unit_price ?? ""} onChange={(e) => setRows((s) => ({ ...s, [i.id]: { available_quantity: s[i.id]?.available_quantity ?? String(i.quantity), unit_price: e.target.value } }))} />
                <Input aria-label="تعداد موجود" placeholder="موجودی" dir="ltr" value={rows[i.id]?.available_quantity ?? String(i.quantity)} onChange={(e) => setRows((s) => ({ ...s, [i.id]: { unit_price: s[i.id]?.unit_price ?? "", available_quantity: e.target.value } }))} /></>}
            </div>))}
          {mine ? (
            <div className="space-y-2 text-sm"><KeyValue items={[["مجموع", formatToman(mine.total)], ["حمل", formatToman(mine.delivery_cost)], ["زمان تحویل", `${formatNumber(mine.delivery_days)} روز`], ["وضعیت", <StatusBadge key="s" status={mine.status} label={mine.status_display} />]]} />
              {mine.status === "countered" && <div className="flex flex-wrap items-center gap-2 rounded-lg bg-warning-soft p-3">پیشنهاد متقابل خریدار: <Money value={mine.counter_total} strong /><ActionButton label="پذیرش" variant="success" path={`/rfqs/supplier/quotations/${mine.id}/accept-counter/`} body={{}} onDone={() => q.refetch()} /></div>}
              {["submitted", "countered"].includes(mine.status) && <ActionButton label="پس گرفتن پیشنهاد" confirm="پیشنهاد پس گرفته شود؟" path={`/rfqs/supplier/quotations/${mine.id}/withdraw/`} body={{}} onDone={() => q.refetch()} />}</div>
          ) : r.status === "open" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div><Label htmlFor="dc">هزینه حمل</Label><Input id="dc" dir="ltr" value={meta.delivery_cost} onChange={(e) => setMeta({ ...meta, delivery_cost: e.target.value })} /></div>
              <div><Label htmlFor="dd">زمان تحویل (روز)</Label><Input id="dd" dir="ltr" value={meta.delivery_days} onChange={(e) => setMeta({ ...meta, delivery_days: e.target.value })} /></div>
              <div><Label htmlFor="vu">اعتبار پیشنهاد تا</Label><JalaliDateTimeInput id="vu" value={meta.valid_until} onChange={(v) => setMeta({ ...meta, valid_until: v })} /></div>
              <div><Label htmlFor="nt">توضیحات</Label><Input id="nt" value={meta.notes} onChange={(e) => setMeta({ ...meta, notes: e.target.value })} /></div>
              <div className="flex gap-2 sm:col-span-2"><Button loading={busy} onClick={submit}>ارسال پیشنهاد</Button><ActionButton label="عدم تمایل" reason="optional" confirm="این استعلام رد شود؟" path={`/rfqs/supplier/${r.id}/decline/`} body={{}} onDone={() => q.refetch()} /></div>
            </div>) : <p className="text-sm text-muted-foreground">مهلت این استعلام به پایان رسیده است.</p>}
        </CardContent></Card>
        <Card><CardHeader><CardTitle>اطلاعات</CardTitle></CardHeader><CardContent><KeyValue cols={1} items={[["شهر تحویل", r.delivery_city || "—"], ["خودرو", `${r.vehicle_brand_name} ${r.vehicle_model_name}`.trim() || "—"], ["مهلت تحویل", jDate(r.delivery_deadline)], ["توضیحات", r.notes || "—"]]} /></CardContent></Card>
      </div>
    </>
  );
}

export function SupplierQuotations() {
  return (
    <ListPage<any> title="پیشنهادهای قیمت" endpoint="/rfqs/supplier/quotations/" searchable={false} rowHref={(r) => `/supplier/rfqs/${r.rfq}`}
      columns={[{ key: "rfq_number", header: "استعلام", render: (r: any) => <span className="ltr">{r.rfq_number}</span> }, { key: "rfq_title", header: "عنوان" }, money("total", "مبلغ"), { key: "counter_total", header: "پیشنهاد متقابل", render: (r: any) => (r.counter_total ? <Money value={r.counter_total} /> : "—") }, date("valid_until", "اعتبار", true), status()]} />
  );
}

/* ------------------------------------------------------------------ customers / staff / profile */

export function SupplierCustomers() {
  return (
    <ListPage<any> title="مشتریان" description="مشتریان ویژه، تخفیف اختصاصی و سقف اعتبار" endpoint="/suppliers/me/customers/" createTitle="افزودن مشتری" canDelete
      fields={[{ name: "buyer_phone", label: "موبایل خریدار", type: "phone", required: true }, { name: "is_vip", label: "مشتری ویژه", type: "switch" }, { name: "discount_bp", label: "تخفیف دائمی (صدم درصد)", type: "number", help: "۵۰۰ = ۵٪" },
        { name: "credit_limit", label: "سقف اعتبار", type: "money" }, { name: "notes", label: "یادداشت", type: "textarea" }]}
      columns={[{ key: "workshop_name", header: "مشتری", render: (r: any) => r.workshop_name || r.buyer_name || `#${r.buyer}` }, bool("is_vip", "ویژه", "ویژه", "عادی"), { key: "discount_bp", header: "تخفیف", render: (r: any) => `${formatNumber(r.discount_bp / 100)}٪` },
        money("credit_limit", "سقف اعتبار"), { key: "orders_count", header: "سفارش‌ها", render: (r: any) => formatNumber(r.orders_count ?? 0) }, money("total_spent", "جمع خرید")]} />
  );
}

export function SupplierStaff() {
  const perms = useApi<any>("/suppliers/me/permissions/");
  const fields: FieldDef[] = [{ name: "phone", label: "موبایل", type: "phone", required: true }, { name: "first_name", label: "نام" }, { name: "last_name", label: "نام خانوادگی" },
    { name: "role", label: "نقش", type: "select", required: true, options: [{ value: "manager", label: "مدیر" }, { value: "sales_rep", label: "نماینده فروش" }, { value: "warehouse", label: "انباردار" }, { value: "accountant", label: "حسابدار" }] },
    { name: "warehouse", label: "انبار", type: "select", source: { endpoint: "/suppliers/me/warehouses/", label: "name" } },
    { name: "permissions", label: "دسترسی‌ها", type: "multiselect", options: (perms.data?.available ?? []).map((p: any) => ({ value: p.code, label: p.label })) }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }];
  return (
    <ListPage<any> title="کارکنان" endpoint="/suppliers/me/staff/" searchable={false} fields={fields} editFields={fields.filter((f) => f.name !== "phone")} createTitle="افزودن کارمند" canDelete
      columns={[{ key: "user", header: "نام", render: (r: any) => r.user?.full_name || r.user?.phone || "—" }, { key: "role_display", header: "نقش" }, bool("is_active", "وضعیت")]} />
  );
}

export function SupplierProfile() {
  const q = useApi<any>("/suppliers/me/");
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const s = q.data;
  return (
    <>
      <PageHeader title="پروفایل کسب‌وکار" actions={<StatusBadge status={s.verification_status} label={s.verification_status_display} />} description={s.verification_note || undefined} />
      <Tabs defaultValue="p"><TabsList><TabsTrigger value="p">اطلاعات</TabsTrigger><TabsTrigger value="d">مدارک و تصاویر</TabsTrigger></TabsList>
        <TabsContent value="p"><Card><CardContent>
          <FormBuilder initial={s} fields={[{ name: "company_name", label: "نام تجاری", required: true }, { name: "legal_name", label: "نام حقوقی" }, { name: "business_type", label: "نوع کسب‌وکار" }, { name: "phone", label: "تلفن", type: "phone" }, { name: "sales_contact_name", label: "مسئول فروش" },
            { name: "sales_phone", label: "موبایل فروش", type: "phone" }, { name: "email", label: "ایمیل", type: "email" }, { name: "city", label: "شهر" }, { name: "address", label: "نشانی" }, { name: "economic_code", label: "کد اقتصادی" }, { name: "national_id", label: "شناسه ملی" },
            { name: "iban", label: "شماره شبا", help: "برای تسویه حساب؛ با IR شروع می‌شود." }, { name: "min_order_amount", label: "حداقل مبلغ سفارش", type: "money" },
            { name: "brands", label: "برندهای عرضه‌شده", type: "multiselect", source: { endpoint: "/products/brands/", label: "name" } }, { name: "categories", label: "دسته‌های عرضه‌شده", type: "multiselect", source: { endpoint: "/products/categories/", label: "name" } },
            { name: "return_policy", label: "شرایط مرجوعی", type: "textarea" }, { name: "warranty_policy", label: "شرایط گارانتی", type: "textarea" }, { name: "description", label: "معرفی", type: "textarea" }, { name: "logo", label: "لوگو", type: "image" }]}
            onSubmit={async (b) => { try { await api("/suppliers/me/", { method: "PATCH", body: b }); toast.success("پروفایل ذخیره شد."); q.refetch(); } catch (e: any) { toast.error(e.message); throw e; } }} />
        </CardContent></Card></TabsContent>
        <TabsContent value="d"><div className="space-y-6">
          <ResourceList<any> title="مدارک" endpoint="/suppliers/me/documents/" searchable={false} createTitle="بارگذاری مدرک" canDelete
            fields={[{ name: "kind", label: "نوع", required: true }, { name: "title", label: "عنوان" }, { name: "file", label: "فایل", type: "file", required: true }]}
            columns={[{ key: "kind", header: "نوع" }, { key: "title", header: "عنوان" }, status("status", "status"), { key: "review_note", header: "یادداشت بررسی", hideOnMobile: true }]} />
          <ResourceList<any> title="گالری" endpoint="/suppliers/me/photos/" searchable={false} createTitle="افزودن تصویر" canDelete
            fields={[{ name: "image", label: "تصویر", type: "image", required: true }, { name: "caption", label: "توضیح" }]}
            columns={[{ key: "image", header: "تصویر", render: (r: any) => <img src={r.image} alt={r.caption || "تصویر"} className="h-12 w-16 rounded object-cover" /> }, { key: "caption", header: "توضیح" }]} />
        </div></TabsContent>
      </Tabs>
    </>
  );
}

export { Boxes, Link, Package, RefreshCcw, ShoppingCart, Users, del, useMemo, EmptyState };
