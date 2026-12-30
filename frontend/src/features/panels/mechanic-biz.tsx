"use client";

import { Boxes, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, Switch } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi } from "@/hooks/use-api";
import { api, put } from "@/lib/api";
import { WEEKDAYS, WEEKDAY_ORDER, formatNumber, isoDate } from "@/lib/format";

import { FormDialogButton, bool, date, dateTime, money } from "./kit";

/* ------------------------------------------------------------------ services */

export function MechanicServices() {
  return (
    <>
      <PageHeader title="خدمات و نرخ دستمزد" description="خدماتی که ارائه می‌دهید، نرخ و مدت‌زمان هر کدام (در رزرو آنلاین نمایش داده می‌شود)." />
      <ResourceList<any> endpoint="/workshops/me/services/" createTitle="افزودن خدمت" canDelete searchPlaceholder="نام خدمت..."
        fields={[{ name: "service", label: "خدمت از کاتالوگ", type: "select", required: true, source: { endpoint: "/services/", label: "name" } },
          { name: "title", label: "عنوان نمایشی (اختیاری)" }, { name: "labor_price", label: "نرخ دستمزد (حداقل)", type: "money", required: true }, { name: "price_max", label: "نرخ حداکثر", type: "money" },
          { name: "duration_minutes", label: "مدت (دقیقه)", type: "number", required: true, defaultValue: 60 }, { name: "at_home_available", label: "امکان خدمت در محل", type: "switch" },
          { name: "is_active", label: "فعال", type: "switch", defaultValue: true }, { name: "description", label: "توضیحات", type: "textarea" }]}
        columns={[{ key: "display_title", header: "خدمت" }, { key: "category_name", header: "دسته", hideOnMobile: true }, money("labor_price", "نرخ دستمزد"),
          { key: "duration_minutes", header: "مدت", render: (r: any) => `${formatNumber(r.duration_minutes)} دقیقه` }, bool("is_active", "وضعیت")]} />
    </>
  );
}

/* ------------------------------------------------------------------ inventory */

export function WorkshopInventory() {
  const [tab, setTab] = useState("stock");
  const val = useApi<any>("/inventory/workshop/valuation/");
  const op = (title: string, action: string, withCost: boolean, r: any, refresh: () => void) => (
    <FormDialogButton label={title} title={`${title} — ${r.name}`} path={`/inventory/workshop/${r.id}/${action}/`} onDone={refresh}
      fields={[{ name: "quantity", label: action === "adjust" ? "موجودی جدید" : "تعداد", type: "number", required: true },
        ...(withCost ? [{ name: "unit_cost", label: "قیمت واحد", type: "money" } as FieldDef] : []), { name: "note", label: "توضیح", required: action === "adjust" }]} />
  );
  return (
    <>
      <PageHeader title="انبار تعمیرگاه" description={val.data ? `ارزش کل موجودی: ${formatNumber(val.data.total_value ?? 0)} تومان` : undefined} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList><TabsTrigger value="stock">موجودی</TabsTrigger><TabsTrigger value="moves">گردش کالا</TabsTrigger></TabsList>
        <TabsContent value="stock">
          <ResourceList<any> endpoint="/inventory/workshop/" createTitle="کالای جدید" canDelete searchPlaceholder="نام یا کد کالا..."
            fields={[{ name: "name", label: "نام کالا", required: true }, { name: "sku", label: "کد" }, { name: "brand", label: "برند" }, { name: "unit", label: "واحد", defaultValue: "عدد" },
              { name: "min_quantity", label: "حداقل موجودی (هشدار)", type: "number", defaultValue: 0 }, { name: "sale_price", label: "قیمت فروش", type: "money" }, { name: "location", label: "محل نگهداری" },
              { name: "branch", label: "شعبه", type: "select", source: { endpoint: "/workshops/me/branches/", label: "name" } }, { name: "supplier", label: "تأمین‌کننده", type: "select", source: { endpoint: "/suppliers/", label: "company_name" } }]}
            columns={[{ key: "name", header: "کالا", render: (r: any) => <><b>{r.name}</b>{r.sku && <span className="ltr text-xs text-muted-foreground"> {r.sku}</span>}</> },
              { key: "quantity", header: "موجودی", render: (r: any) => <span className="flex items-center gap-1.5">{formatNumber(Number(r.quantity))} {r.unit}{r.is_low && <StatusBadge status="overdue" label="کم" />}</span> },
              money("avg_cost", "میانگین خرید"), money("sale_price", "قیمت فروش"), money("value", "ارزش")]}
            rowActions={(r, refresh) => <>{op("ورود", "receive", true, r, refresh)}{op("خروج", "issue", false, r, refresh)}{op("اصلاح", "adjust", false, r, refresh)}</>} />
        </TabsContent>
        <TabsContent value="moves">
          <MovementsTable endpoint="/inventory/workshop/movements/" />
        </TabsContent>
      </Tabs>
    </>
  );
}

export function MovementsTable({ endpoint }: { endpoint: string }) {
  const q = useApi<any>(endpoint);
  const rows = Array.isArray(q.data) ? q.data : q.data?.results ?? [];
  return (
    <Card>
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : (
        <DataTableLazy loading={q.isLoading} rows={rows} />
      )}
    </Card>
  );
}

import { DataTable } from "@/components/tables/data-table";
import { jDateTime } from "@/lib/format";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

function DataTableLazy({ loading, rows }: { loading: boolean; rows: any[] }) {
  return (
    <DataTable loading={loading} rows={rows} columns={[{ key: "created_at", header: "زمان", render: (r: any) => jDateTime(r.created_at) }, { key: "kind_display", header: "نوع" },
      { key: "name", header: "کالا", render: (r: any) => r.item_name ?? r.product_name }, { key: "warehouse_name", header: "انبار", hideOnMobile: true, render: (r: any) => r.warehouse_name ?? "—" },
      { key: "quantity", header: "تعداد", render: (r: any) => formatNumber(Number(r.quantity)) }, { key: "quantity_after", header: "موجودی پس از", render: (r: any) => formatNumber(Number(r.quantity_after)) },
      { key: "ref", header: "مرجع", hideOnMobile: true, render: (r: any) => r.repair_number || r.order_number || r.reference || r.note || "—" }]} />
  );
}

/* ------------------------------------------------------------------ staff */

export function MechanicStaff() {
  const perms = useApi<any>("/workshops/me/permissions/");
  const fields: FieldDef[] = [
    { name: "phone", label: "موبایل", type: "phone", required: true }, { name: "first_name", label: "نام" }, { name: "last_name", label: "نام خانوادگی" },
    { name: "role", label: "نقش", type: "select", required: true, options: [{ value: "manager", label: "مدیر" }, { value: "mechanic", label: "مکانیک" }, { value: "receptionist", label: "پذیرش" }, { value: "accountant", label: "حسابدار" }, { value: "purchaser", label: "کارپرداز" }] },
    { name: "title", label: "عنوان شغلی" }, { name: "branch", label: "شعبه", type: "select", source: { endpoint: "/workshops/me/branches/", label: "name" } },
    { name: "monthly_salary", label: "حقوق ماهانه", type: "money" }, { name: "commission_bp", label: "پورسانت (صدم درصد)", type: "number", help: "۱۰۰۰ = ۱۰٪" },
    { name: "permissions", label: "دسترسی‌ها", type: "multiselect", options: (perms.data?.available ?? []).map((p: any) => ({ value: p.code, label: p.label })) },
    { name: "is_active", label: "فعال", type: "switch", defaultValue: true },
  ];
  return (
    <>
      <PageHeader title="کارکنان" description="کارکنان، نقش‌ها و دسترسی‌ها" />
      <div className="space-y-6">
        <ResourceList<any> endpoint="/workshops/me/staff/" fields={fields} editFields={fields.filter((f) => f.name !== "phone")} createTitle="افزودن کارمند" canDelete
          columns={[{ key: "full", header: "نام", render: (r: any) => `${r.user?.full_name ?? r.first_name ?? ""}`.trim() || r.phone }, { key: "role_display", header: "نقش" }, { key: "branch_name", header: "شعبه", hideOnMobile: true, render: (r: any) => r.branch_name || "—" },
            money("monthly_salary", "حقوق"), bool("is_active", "وضعیت")]} />
        <ResourceList<any> title="شیفت‌ها" endpoint="/workshops/me/shifts/" searchable={false} createTitle="شیفت جدید" canDelete
          fields={[{ name: "staff", label: "کارمند", type: "select", required: true, source: { endpoint: "/workshops/me/staff/", label: (r: any) => `${r.user?.full_name ?? ""}` || r.phone } },
            { name: "date", label: "تاریخ", type: "date", required: true, defaultValue: isoDate() }, { name: "start_time", label: "شروع", type: "time", required: true }, { name: "end_time", label: "پایان", type: "time", required: true }, { name: "note", label: "توضیح" }]}
          columns={[{ key: "staff_name", header: "کارمند" }, date("date", "تاریخ"), { key: "start_time", header: "شروع", render: (r: any) => <span className="ltr">{String(r.start_time).slice(0, 5)}</span> }, { key: "end_time", header: "پایان", render: (r: any) => <span className="ltr">{String(r.end_time).slice(0, 5)}</span> }]} />
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ profile + branches */

export function MechanicProfile() {
  const q = useApi<any>("/workshops/me/");
  const [tab, setTab] = useState("profile");
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const w = q.data;
  return (
    <>
      <PageHeader title="پروفایل و شعب" actions={<StatusBadge status={w.verification_status} label={w.verification_status_display} />} description={w.verification_note || undefined} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList><TabsTrigger value="profile">پروفایل</TabsTrigger><TabsTrigger value="branches">شعب و ساعت کاری</TabsTrigger><TabsTrigger value="time">تعطیلی‌ها</TabsTrigger><TabsTrigger value="docs">مدارک و تصاویر</TabsTrigger></TabsList>
        <TabsContent value="profile"><Card><CardContent>
          <FormBuilder initial={w} fields={[{ name: "name", label: "نام تعمیرگاه", required: true }, { name: "workshop_type", label: "نوع", type: "select", options: [{ value: "general", label: "تعمیرگاه عمومی" }, { value: "oil_change", label: "تعویض روغن" }, { value: "electric", label: "برق خودرو" }, { value: "body", label: "صافکاری و نقاشی" }, { value: "tire", label: "لاستیک" }, { value: "battery", label: "باتری" }, { value: "transmission", label: "گیربکس" }, { value: "diagnostic", label: "عیب‌یابی" }] },
            { name: "phone", label: "تلفن", type: "phone" }, { name: "email", label: "ایمیل", type: "email" }, { name: "website", label: "وب‌سایت" }, { name: "city", label: "شهر" }, { name: "address", label: "نشانی" },
            { name: "license_number", label: "شماره پروانه" }, { name: "established_year", label: "سال تأسیس", type: "number" }, { name: "lat", label: "عرض جغرافیایی", type: "number" }, { name: "lng", label: "طول جغرافیایی", type: "number" },
            { name: "auto_confirm_bookings", label: "تأیید خودکار رزروها", type: "switch" }, { name: "home_service", label: "خدمت در محل", type: "switch" },
            { name: "supported_brands", label: "برندهای پشتیبانی‌شده", type: "multiselect", source: { endpoint: "/vehicles/brands/", label: "name" } },
            { name: "description", label: "معرفی", type: "textarea" }, { name: "logo", label: "لوگو", type: "image" }, { name: "cover", label: "تصویر کاور", type: "image" }]}
            onSubmit={async (b) => { try { await api("/workshops/me/", { method: "PATCH", body: b }); toast.success("پروفایل ذخیره شد."); q.refetch(); } catch (e: any) { toast.error(e.message); throw e; } }} />
        </CardContent></Card></TabsContent>
        <TabsContent value="branches"><BranchesManager /></TabsContent>
        <TabsContent value="time"><div className="space-y-6">
          <ResourceList<any> title="روزهای تعطیل" endpoint="/workshops/me/holidays/" searchable={false} createTitle="تعطیلی جدید" canDelete
            fields={[{ name: "branch", label: "شعبه", type: "select", required: true, source: { endpoint: "/workshops/me/branches/", label: "name" } }, { name: "date", label: "تاریخ", type: "date", required: true }, { name: "title", label: "عنوان" }]}
            columns={[date("date", "تاریخ"), { key: "title", header: "عنوان" }]} />
          <ResourceList<any> title="بازه‌های مسدود" endpoint="/workshops/me/blocked-slots/" searchable={false} createTitle="مسدودسازی بازه" canDelete
            fields={[{ name: "branch", label: "شعبه", type: "select", required: true, source: { endpoint: "/workshops/me/branches/", label: "name" } }, { name: "starts_at", label: "از", type: "datetime", required: true }, { name: "ends_at", label: "تا", type: "datetime", required: true }, { name: "reason", label: "دلیل" }]}
            columns={[dateTime("starts_at", "از"), dateTime("ends_at", "تا"), { key: "reason", header: "دلیل" }]} />
        </div></TabsContent>
        <TabsContent value="docs"><div className="space-y-6">
          <ResourceList<any> title="مدارک احراز هویت" endpoint="/workshops/me/documents/" searchable={false} createTitle="بارگذاری مدرک" canDelete
            fields={[{ name: "kind", label: "نوع", type: "select", required: true, options: [{ value: "license", label: "پروانه کسب" }, { value: "identity", label: "مدرک هویتی" }, { value: "certificate", label: "گواهی فنی" }, { value: "other", label: "سایر" }] }, { name: "title", label: "عنوان" }, { name: "file", label: "فایل", type: "file", required: true }]}
            columns={[{ key: "kind_display", header: "نوع" }, { key: "title", header: "عنوان" }, { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={({ pending: "در انتظار", approved: "تأیید شده", rejected: "رد شده" } as any)[r.status] ?? r.status} /> }, { key: "review_note", header: "یادداشت بررسی", hideOnMobile: true }]} />
          <ResourceList<any> title="گالری تصاویر" endpoint="/workshops/me/photos/" searchable={false} createTitle="افزودن تصویر" canDelete
            fields={[{ name: "image", label: "تصویر", type: "image", required: true }, { name: "caption", label: "توضیح" }]}
            columns={[{ key: "image", header: "تصویر", render: (r: any) => <img src={r.image} alt={r.caption || "تصویر تعمیرگاه"} className="h-12 w-16 rounded object-cover" /> }, { key: "caption", header: "توضیح" }]} />
        </div></TabsContent>
      </Tabs>
    </>
  );
}

function BranchesManager() {
  const q = useApi<any>("/workshops/me/branches/");
  const [open, setOpen] = useState<number | null>(null);
  const branchFields: FieldDef[] = [{ name: "name", label: "نام شعبه", required: true }, { name: "phone", label: "تلفن", type: "phone" }, { name: "city", label: "شهر" }, { name: "address", label: "نشانی" },
    { name: "lat", label: "عرض جغرافیایی", type: "number" }, { name: "lng", label: "طول جغرافیایی", type: "number" }, { name: "service_bays", label: "تعداد جایگاه", type: "number", defaultValue: 1 },
    { name: "slot_minutes", label: "طول هر بازه نوبت (دقیقه)", type: "number", defaultValue: 30 }, { name: "is_main", label: "شعبه اصلی", type: "switch" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }];
  const rows: any[] = Array.isArray(q.data) ? q.data : q.data?.results ?? [];
  return (
    <div className="space-y-6">
      <ResourceList<any> title="شعب" endpoint="/workshops/me/branches/" searchable={false} fields={branchFields} createTitle="شعبه جدید" canDelete paginated={false}
        columns={[{ key: "name", header: "نام" }, { key: "city", header: "شهر" }, { key: "service_bays", header: "جایگاه", render: (r: any) => formatNumber(r.service_bays) }, bool("is_main", "اصلی", "اصلی", "فرعی"), bool("is_active", "وضعیت")]}
        rowActions={(r) => <Button size="sm" variant="outline" onClick={() => setOpen(open === r.id ? null : r.id)}>ساعت کاری</Button>} />
      {open && rows.find((b) => b.id === open) && <WorkingHoursEditor branch={rows.find((b) => b.id === open)} onSaved={() => q.refetch()} />}
    </div>
  );
}

function WorkingHoursEditor({ branch, onSaved }: { branch: any; onSaved: () => void }) {
  const init = () => WEEKDAY_ORDER.map((d) => {
    const h = (branch.working_hours ?? []).find((x: any) => x.weekday === d);
    return { weekday: d, opens_at: h?.opens_at?.slice(0, 5) ?? "08:00", closes_at: h?.closes_at?.slice(0, 5) ?? "18:00", is_closed: h ? !!h.is_closed : d === 4 };
  });
  const [rows, setRows] = useState(init);
  useEffect(() => setRows(init()), [branch.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const upd = (i: number, k: string, v: any) => setRows((s) => s.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  return (
    <Card><CardHeader><CardTitle>ساعت کاری — {branch.name}</CardTitle></CardHeader><CardContent className="space-y-2">
      {rows.map((r, i) => (
        <div key={r.weekday} className="flex flex-wrap items-center gap-3 border-b border-dashed pb-2 last:border-0">
          <span className="w-24 text-sm font-medium">{WEEKDAYS[r.weekday]}</span>
          <label className="flex items-center gap-2 text-xs"><Switch checked={!r.is_closed} onCheckedChange={(v) => upd(i, "is_closed", !v)} aria-label={`باز بودن ${WEEKDAYS[r.weekday]}`} /> باز</label>
          <TimeInput disabled={r.is_closed} aria-label="شروع" value={r.opens_at} onChange={(v) => upd(i, "opens_at", v)} />
          <span className="text-xs">تا</span>
          <TimeInput disabled={r.is_closed} aria-label="پایان" value={r.closes_at} onChange={(v) => upd(i, "closes_at", v)} />
        </div>))}
      <Button onClick={() => put(`/workshops/me/branches/${branch.id}/working-hours/`, rows.map((r) => ({ weekday: r.weekday, is_closed: r.is_closed, opens_at: r.is_closed ? null : r.opens_at, closes_at: r.is_closed ? null : r.closes_at })))
        .then(() => { toast.success("ساعت کاری ذخیره شد."); onSaved(); }).catch((e) => toast.error(e.message))}>ذخیره ساعت کاری</Button>
    </CardContent></Card>
  );
}

export { Boxes, KeyValue, NativeSelect, Plus };
