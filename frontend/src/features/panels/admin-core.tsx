"use client";

import { Activity, Banknote, Building2, CarFront, CreditCard, Eye, LifeBuoy, PackageCheck, ShieldCheck, Store, Undo2, Users, Wallet, Wrench } from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { TrendChart } from "@/components/charts/charts";
import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { Money } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { DataTable } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { NativeSelect } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi } from "@/hooks/use-api";
import { api, post } from "@/lib/api";
import { formatNumber, formatToman, jDate, jDateTime } from "@/lib/format";
import { useAuth } from "@/stores/auth";

import { ActionButton, FormDialogButton, StatsGrid, bool, dateTime, money, status } from "./kit";
import { DateRange } from "./business";

/* ------------------------------------------------------------------ dashboard */

export function AdminDashboard() {
  return (
    <>
      <PageHeader title="داشبورد مدیریت" description="نمای کلی پلتفرم" />
      <StatsGrid endpoint="/admin/dashboard/" stats={[
        { label: "کاربران", value: (d) => formatNumber(d.total_users), icon: Users, href: "/admin/users", hint: (d) => `فعال ۳۰ روز: ${formatNumber(d.active_users_30d)}` },
        { label: "تعمیرگاه‌ها", value: (d) => formatNumber(d.workshops), icon: Building2, href: "/admin/workshops", hint: (d) => `در انتظار تأیید: ${formatNumber(d.pending_workshops)}` },
        { label: "تأمین‌کنندگان", value: (d) => formatNumber(d.suppliers), icon: Store, href: "/admin/suppliers", hint: (d) => `در انتظار تأیید: ${formatNumber(d.pending_suppliers)}` },
        { label: "خودروها", value: (d) => formatNumber(d.vehicles), icon: CarFront },
        { label: "حجم معاملات (GMV)", value: (d) => formatToman(d.gmv), icon: Banknote, tone: "success" },
        { label: "درآمد پلتفرم", value: (d) => formatToman(d.platform_revenue), icon: Wallet, tone: "success", hint: (d) => `این ماه: ${formatToman(d.commissions_month)}` },
        { label: "سفارش‌ها و تعمیرات", value: (d) => `${formatNumber(d.orders)} / ${formatNumber(d.repair_orders)}`, icon: PackageCheck, tone: "accent" },
        { label: "تیکت‌های باز", value: (d) => formatNumber(d.open_tickets), icon: LifeBuoy, tone: "warning", href: "/admin/tickets" },
        { label: "پرداخت‌های در انتظار", value: (d) => formatNumber(d.pending_payments), icon: CreditCard, tone: "warning", href: "/admin/payments" },
        { label: "بازپرداخت‌های درخواستی", value: (d) => formatNumber(d.pending_refunds), icon: Undo2, tone: "danger", href: "/admin/refunds" },
        { label: "تسویه‌های در جریان", value: (d) => formatToman(d.pending_settlements), icon: Wallet, tone: "warning", href: "/admin/settlements" },
        { label: "نوبت‌ها", value: (d) => formatNumber(d.appointments), icon: Wrench, href: "/admin/appointments" },
      ]}>
        {(d) => (
          <div className="grid gap-6 xl:grid-cols-3">
            <Card><CardHeader><CardTitle>رشد کاربران (۳۰ روز)</CardTitle></CardHeader><CardContent><TrendChart data={d.user_growth} money={false} name="کاربر جدید" /></CardContent></Card>
            <Card><CardHeader><CardTitle>حجم فروش قطعات</CardTitle></CardHeader><CardContent><TrendChart data={d.gmv_series} name="GMV" /></CardContent></Card>
            <Card><CardHeader><CardTitle>پرداخت‌های موفق</CardTitle></CardHeader><CardContent><TrendChart data={d.payments_series} name="پرداخت" /></CardContent></Card>
          </div>
        )}
      </StatsGrid>
    </>
  );
}

/* ------------------------------------------------------------------ generic detail viewer */

const HIDE = new Set(["history", "messages", "events"]);

function renderValue(v: any): ReactNode {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "boolean") return v ? "بله" : "خیر";
  if (typeof v === "number") return formatNumber(v);
  if (typeof v === "string") return /^\d{4}-\d{2}-\d{2}T/.test(v) ? jDateTime(v) : v;
  if (Array.isArray(v)) return `${formatNumber(v.length)} مورد`;
  if (typeof v === "object") return v.full_name ?? v.name ?? JSON.stringify(v);
  return String(v);
}

export function DetailButton({ endpoint, id, title }: { endpoint: string; id: number; title: string }) {
  const [open, setOpen] = useState(false);
  const q = useApi<any>(open ? `${endpoint}${id}/` : null);
  const d = q.data;
  const lists = d ? Object.entries(d).filter(([, v]) => Array.isArray(v) && v.length && typeof v[0] === "object" && !HIDE.has("")) : [];
  return (
    <>
      <Button size="icon-sm" variant="ghost" aria-label="جزئیات" onClick={() => setOpen(true)}><Eye /></Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title={title} size="xl">
          {q.isLoading ? <LoadingBlock /> : q.error ? <ErrorState message={(q.error as Error).message} /> : d && (
            <div className="space-y-4">
              <KeyValue items={detailItems(d)} />
              {lists.map(([k, rows]: any) => (
                <div key={k}><h4 className="mb-1 text-sm font-bold">{LABELS[k] ?? k}</h4>
                  <DataTable dense rows={rows.map((r: any, i: number) => ({ id: r.id ?? i, ...r }))} columns={Object.keys(rows[0]).filter((c) => typeof rows[0][c] !== "object" && !c.endsWith("_id")).slice(0, 6).map((c) => ({ key: c, header: LABELS[c] ?? c, render: (r: any) => renderValue(r[c]) }))} /></div>
              ))}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}


/** Builds unique, human-readable rows: prefers *_display / *_number / *_name over raw ids and drops technical fields. */
function detailItems(d: Record<string, any>): [string, ReactNode][] {
  const rows: [string, ReactNode][] = [];
  const seen = new Set<string>();
  for (const [k, v] of Object.entries(d)) {
    if (Array.isArray(v) || k === "id" || k.endsWith("_id")) continue;
    if (`${k}_display` in d || `${k}_number` in d || `${k}_name` in d) continue; // a friendlier sibling exists
    const base = k.replace(/_(display|number|name)$/, "");
    const label = LABELS[k] ?? LABELS[base] ?? LABELS[`${base}_display`] ?? base.replace(/_/g, " ");
    if (seen.has(label)) continue;
    seen.add(label);
    rows.push([label, renderValue(v)]);
  }
  return rows;
}

const LABELS: Record<string, string> = { invoice: "فاکتور", order: "سفارش", refunded_amount: "مبلغ بازپرداخت‌شده", card_mask: "شماره کارت", paid_at: "زمان پرداخت", payment: "پرداخت", repair_order: "سفارش تعمیر", workshop: "تعمیرگاه", supplier: "تأمین‌کننده", branch: "شعبه", vehicle: "خودرو", assigned_mechanic: "مکانیک", approval_status: "تأیید مشتری", total_amount: "مبلغ کل", tax_amount: "مالیات", mileage_in: "کارکرد ورود", fuel_level: "سطح سوخت", source: "منبع", customer_notes: "توضیحات مشتری", internal_notes: "یادداشت داخلی", confirmed_at: "زمان تأیید", shipped_at: "زمان ارسال", delivered_at: "زمان تحویل", cancelled_at: "زمان لغو", shipping_city: "شهر", shipping_address: "نشانی", recipient_phone: "موبایل گیرنده", recipient_name: "گیرنده", buyer_note: "یادداشت خریدار", supplier_note: "یادداشت تأمین‌کننده",  number: "شماره", status: "وضعیت", status_display: "وضعیت", total: "مبلغ کل", subtotal: "جمع اقلام", discount: "تخفیف", created_at: "تاریخ ثبت", supplier_name: "تأمین‌کننده",
  buyer: "خریدار", buyer_workshop_name: "تعمیرگاه خریدار", payment_status: "پرداخت", payment_status_display: "وضعیت پرداخت", shipping_cost: "هزینه ارسال", commission_amount: "کارمزد", items: "اقلام", shipments: "مرسوله‌ها",
  returns: "مرجوعی‌ها", workshop_name: "تعمیرگاه", customer: "مشتری", vehicle_name: "خودرو", vehicle_plate: "پلاک", starts_at: "زمان شروع", ends_at: "پایان", service_name: "خدمت", description: "شرح", quantity: "تعداد", unit_price: "قیمت واحد",
  product_name: "کالا", title: "عنوان", delivery_city: "شهر تحویل", notes: "توضیحات", quotations_count: "تعداد پیشنهاد", labor_total: "دستمزد", parts_total: "قطعات", mechanic_name: "مکانیک", reported_issue: "مشکل اعلامی",
  inspections: "بازدیدها", photos: "تصاویر", estimates: "برآوردها", method: "روش", amount: "مبلغ", payer_name: "پرداخت‌کننده", ref_id: "شناسه مرجع", provider: "درگاه", purpose_display: "بابت", purpose: "بابت" };

/* ------------------------------------------------------------------ users */

const ROLE_OPTS = [["customer", "مشتری"], ["mechanic", "مکانیک"], ["workshop_owner", "مالک تعمیرگاه"], ["workshop_staff", "کارمند تعمیرگاه"], ["supplier", "تأمین‌کننده"], ["supplier_staff", "کارمند تأمین‌کننده"], ["support", "پشتیبان"], ["admin", "مدیر"]].map(([value, label]) => ({ value, label }));
const ROLE_FA = Object.fromEntries(ROLE_OPTS.map((o) => [o.value, o.label]));

export function AdminUsers({ role, title = "همه کاربران" }: { role?: string; title?: string }) {
  const me = useAuth((s) => s.user);
  const isAdmin = !!me?.roles.includes("admin");
  return (
    <>
      <PageHeader title={title} />
      <ResourceList<any> endpoint="/admin/users/" params={role ? { role } : undefined} searchPlaceholder="موبایل یا نام..." canEdit={isAdmin}
        editFields={[{ name: "first_name", label: "نام" }, { name: "last_name", label: "نام خانوادگی" }, { name: "email", label: "ایمیل", type: "email" }, { name: "city", label: "شهر" }]}
        filters={role ? [{ name: "status", label: "وضعیت", options: [{ value: "active", label: "فعال" }, { value: "suspended", label: "تعلیق" }, { value: "pending", label: "در انتظار" }] }] : [{ name: "role", label: "نقش", options: ROLE_OPTS }, { name: "status", label: "وضعیت", options: [{ value: "active", label: "فعال" }, { value: "suspended", label: "تعلیق" }, { value: "pending", label: "در انتظار" }] }]}
        columns={[{ key: "full_name", header: "نام", render: (r: any) => r.full_name || "—" }, { key: "phone", header: "موبایل", render: (r: any) => <span className="ltr">{r.phone}</span> },
          { key: "roles", header: "نقش‌ها", hideOnMobile: true, render: (r: any) => (r.roles ?? []).map((x: string) => ROLE_FA[x] ?? x).join("، ") }, status("status", "status_display"), { key: "date_joined", header: "عضویت", hideOnMobile: true, render: (r: any) => jDate(r.date_joined) }]}
        rowActions={(r, refresh) => isAdmin ? <>
          {r.status === "active" ? <ActionButton label="تعلیق" reason="required" confirm="تعلیق حساب کاربر" path={`/admin/users/${r.id}/status/`} body={(reason: string) => ({ status: "suspended", reason })} onDone={refresh} disabled={r.id === me?.id} />
            : <ActionButton label="فعال‌سازی" variant="success" path={`/admin/users/${r.id}/status/`} body={{ status: "active" }} onDone={refresh} />}
          <RolesDialog user={r} onDone={refresh} />
          {(r.roles ?? []).some((x: string) => ["admin", "support"].includes(x)) && r.id !== me?.id && (
            <ActionButton label="ریست ۲FA" reason="optional" confirm="تأیید دومرحله‌ای این کاربر بازنشانی شود؟ در ورود بعدی باید دوباره آن را راه‌اندازی کند و همه‌ی نشست‌هایش بسته می‌شود." path={`/admin/users/${r.id}/mfa-reset/`} body={{}} onDone={refresh} />
          )}
          <ActionButton label="ریست دسترسی" confirm="نشست‌ها و رمز کاربر ریست شود؟" path={`/admin/users/${r.id}/reset-access/`} body={{}} onDone={refresh} />
        </> : null} />
    </>
  );
}

function RolesDialog({ user, onDone }: { user: any; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [sel, setSel] = useState<string[]>(user.roles ?? []);
  const [busy, setBusy] = useState(false);
  const toggle = (v: string) => setSel((c) => (c.includes(v) ? c.filter((x) => x !== v) : [...c, v]));
  const save = async () => {
    setBusy(true);
    try {
      await post(`/admin/users/${user.id}/roles/`, { roles: sel });
      toast.success("نقش‌ها به‌روز شد.");
      onDone();
      setOpen(false);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => { setSel(user.roles ?? []); setOpen(true); }}>نقش‌ها</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title={`نقش‌های ${user.full_name || user.phone}`} size="sm">
          <p className="mb-3 text-sm text-muted-foreground">یک یا چند نقش را انتخاب کنید و ذخیره بزنید.</p>
          <div className="grid gap-2 sm:grid-cols-2" role="group" aria-label="نقش‌ها">
            {ROLE_OPTS.map((o) => (
              <label key={o.value} className={`flex cursor-pointer items-center gap-2 rounded-lg border p-2.5 text-sm ${sel.includes(o.value) ? "border-primary bg-primary-soft" : ""}`}>
                <input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={sel.includes(o.value)} onChange={() => toggle(o.value)} />
                {o.label}
              </label>
            ))}
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <Button variant="outline" onClick={() => setOpen(false)}>انصراف</Button>
            <Button loading={busy} disabled={sel.length === 0} onClick={save}>ذخیره نقش‌ها</Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

/* ------------------------------------------------------------------ verification */

const VERIFY_STATUSES = [["approved", "تأیید"], ["rejected", "رد"], ["needs_documents", "نیازمند مدرک"], ["suspended", "تعلیق"]];

function VerificationDialog({ base, row, onDone }: { base: string; row: any; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const docs = useApi<any[]>(open ? `${base}${row.id}/documents/` : null);
  const [note, setNote] = useState("");
  const verify = (s: string) => post(`${base}${row.id}/verify/`, { status: s, note }).then(() => { toast.success("وضعیت ثبت شد."); onDone(); setOpen(false); }).catch((e) => toast.error(e.message));
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}><ShieldCheck /> بررسی</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title={`بررسی ${row.name ?? row.company_name}`} size="xl">
          <KeyValue items={[["شهر", row.city || "—"], ["نشانی", row.address || "—"], ["تلفن", row.phone || "—"], ["شماره پروانه/اقتصادی", row.license_number || row.economic_code || "—"], ["وضعیت فعلی", row.verification_status_display]]} />
          <h4 className="mt-4 text-sm font-bold">مدارک</h4>
          <DataTable dense loading={docs.isLoading} rows={docs.data} empty={<EmptyState title="مدرکی بارگذاری نشده" />}
            actions={(d: any) => <><ActionButton label="قبول" size="xs" variant="success" path={`${base}${row.id}/documents/${d.id}/review/`} body={{ status: "accepted" }} onDone={() => docs.refetch()} />
              <ActionButton label="رد" size="xs" reason="required" confirm="رد مدرک" path={`${base}${row.id}/documents/${d.id}/review/`} body={(n: string) => ({ status: "rejected", note: n })} onDone={() => docs.refetch()} /></>}
            columns={[{ key: "kind", header: "نوع", render: (d: any) => d.kind_display ?? d.kind }, { key: "title", header: "عنوان" }, { key: "url", header: "فایل", render: (d: any) => (d.url ? <a className="text-primary" href={d.url} target="_blank" rel="noreferrer">مشاهده</a> : "—") }, status("status", "status")]} />
          <div className="mt-4"><Label htmlFor="vnote">یادداشت برای مالک</Label><textarea id="vnote" className="min-h-16 w-full rounded-lg border bg-card p-2 text-sm" value={note} onChange={(e) => setNote(e.target.value)} /></div>
          <div className="mt-3 flex flex-wrap justify-end gap-2">{VERIFY_STATUSES.map(([s, l]) => <Button key={s} size="sm" variant={s === "approved" ? "success" : "outline"} onClick={() => verify(s)}>{l}</Button>)}</div>
        </DialogContent>
      </Dialog>
    </>
  );
}

export function AdminVerification({ kind }: { kind: "workshops" | "suppliers" }) {
  const w = kind === "workshops";
  const base = `/admin/${kind}/`;
  return (
    <>
      <PageHeader title={w ? "احراز تعمیرگاه‌ها" : "احراز تأمین‌کنندگان"} />
      <ResourceList<any> endpoint={base} searchPlaceholder="نام، شهر یا موبایل مالک..." filters={[{ name: "verification_status", label: "وضعیت", options: [["pending", "در انتظار بررسی"], ["needs_documents", "نیازمند مدرک"], ["approved", "تأییدشده"], ["rejected", "ردشده"], ["suspended", "تعلیق"]].map(([value, label]) => ({ value, label })) }]}
        columns={[{ key: "name", header: w ? "تعمیرگاه" : "شرکت", render: (r: any) => r.name ?? r.company_name }, { key: "city", header: "شهر" }, { key: "rating_avg", header: "امتیاز", hideOnMobile: true, render: (r: any) => formatNumber(Number(r.rating_avg)) }, status("verification_status", "verification_status_display")]}
        rowActions={(r, refresh) => <>
          <VerificationDialog base={base} row={r} onDone={refresh} />
          <ActionButton label={r.is_featured ? "حذف ویژه" : "ویژه"} path={`${base}${r.id}/feature/`} body={{ featured: !r.is_featured }} onDone={refresh} />
        </>} />
    </>
  );
}

/* ------------------------------------------------------------------ catalogs */

const crud = (endpoint: string, fields: FieldDef[], columns: any[], title: string, extra?: any) => (
  <ResourceList<any> title={title} endpoint={endpoint} fields={fields} createTitle="افزودن" canDelete columns={columns} {...extra} />
);

export function AdminVehicleCatalog() {
  return (
    <>
      <PageHeader title="کاتالوگ خودرو" description="برندها، مدل‌ها، نسل‌ها، موتورها و تریم‌ها" />
      <Tabs defaultValue="brands"><TabsList><TabsTrigger value="brands">برندها</TabsTrigger><TabsTrigger value="models">مدل‌ها</TabsTrigger><TabsTrigger value="generations">نسل‌ها</TabsTrigger><TabsTrigger value="engines">موتورها</TabsTrigger><TabsTrigger value="trims">تریم‌ها</TabsTrigger><TabsTrigger value="vin">قواعد VIN</TabsTrigger><TabsTrigger value="parts">فهرست قطعات کارخانه</TabsTrigger></TabsList>
        <TabsContent value="brands">{crud("/vehicles/brands/", [{ name: "name", label: "نام", required: true }, { name: "name_en", label: "نام لاتین" }, { name: "country", label: "کشور" }, { name: "sort", label: "ترتیب", type: "number" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "name", header: "نام" }, { key: "name_en", header: "لاتین", render: (r: any) => <span className="ltr">{r.name_en}</span> }, { key: "country", header: "کشور" }, { key: "models_count", header: "مدل‌ها", render: (r: any) => formatNumber(r.models_count) }, bool("is_active", "وضعیت")], "")}</TabsContent>
        <TabsContent value="models">{crud("/vehicles/models/", [{ name: "brand", label: "برند", type: "select", required: true, source: { endpoint: "/vehicles/brands/", label: "name" } }, { name: "name", label: "نام", required: true }, { name: "name_en", label: "نام لاتین" }, { name: "body_type", label: "نوع بدنه" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "name", header: "مدل" }, { key: "brand_name", header: "برند" }, { key: "body_type", header: "بدنه" }, bool("is_active", "وضعیت")], "")}</TabsContent>
        <TabsContent value="generations">{crud("/vehicles/generations/", [{ name: "model", label: "مدل", type: "select", required: true, source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name} ${r.name}` } }, { name: "name", label: "نام نسل", required: true }, { name: "year_from", label: "از سال", type: "number" }, { name: "year_to", label: "تا سال", type: "number" }],
          [{ key: "name", header: "نسل" }, { key: "model", header: "مدل" }, { key: "year_from", header: "از" }, { key: "year_to", header: "تا" }], "")}</TabsContent>
        <TabsContent value="engines">{crud("/vehicles/engines/", [{ name: "code", label: "کد", required: true }, { name: "name", label: "نام", required: true }, { name: "fuel_type", label: "سوخت", type: "select", options: [["gasoline", "بنزین"], ["diesel", "دیزل"], ["cng", "دوگانه‌سوز"], ["hybrid", "هیبرید"], ["electric", "برقی"], ["lpg", "گاز مایع"]].map(([value, label]) => ({ value, label })) }, { name: "capacity_cc", label: "حجم (cc)", type: "number" }, { name: "cylinders", label: "سیلندر", type: "number" }, { name: "turbo", label: "توربو", type: "switch" }],
          [{ key: "name", header: "نام" }, { key: "code", header: "کد", render: (r: any) => <span className="ltr">{r.code}</span> }, { key: "fuel_type_display", header: "سوخت" }, { key: "capacity_cc", header: "حجم" }], "")}</TabsContent>
        <TabsContent value="trims">{crud("/vehicles/trims/", [{ name: "model", label: "مدل", type: "select", required: true, source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name} ${r.name}` } }, { name: "generation", label: "نسل", type: "select", source: { endpoint: "/vehicles/generations/", label: "name" } }, { name: "name", label: "نام تریم", required: true }, { name: "engine", label: "موتور", type: "select", source: { endpoint: "/vehicles/engines/", label: "name" } },
          { name: "transmission", label: "گیربکس" }, { name: "year_from", label: "از سال", type: "number" }, { name: "year_to", label: "تا سال", type: "number" }],
          [{ key: "name", header: "تریم" }, { key: "engine_name", header: "موتور" }, { key: "transmission", header: "گیربکس" }], "")}</TabsContent>
        <TabsContent value="vin">
          <p className="mb-3 text-sm text-muted-foreground">هر قاعده، سه نویسه‌ی اول (WMI) و در صورت نیاز نویسه‌های ۴ تا ۸ شماره‌ی شاسی را به یک برند/مدل/تیپ در کاتالوگ نگاشت می‌کند. «؟» به معنی هر نویسه است؛ دقیق‌ترین قاعده برنده می‌شود. این داده باید از منبع رسمی سازنده تأیید شود.</p>
          {crud("/vehicles/vin-patterns/", [{ name: "wmi", label: "WMI (۳ نویسه)", required: true }, { name: "vds", label: "نویسه‌های ۴ تا ۸ (اختیاری)", help: "حداکثر ۵ نویسه؛ ؟ = هر نویسه" },
            { name: "brand", label: "برند", type: "select", required: true, source: { endpoint: "/vehicles/brands/", label: "name" } }, { name: "model", label: "مدل", type: "select", source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name} ${r.name}` } },
            { name: "trim", label: "تیپ", type: "select", source: { endpoint: "/vehicles/trims/", label: (r: any) => `${r.name}` } }, { name: "engine", label: "موتور", type: "select", source: { endpoint: "/vehicles/engines/", label: "name" } },
            { name: "fuel_type", label: "سوخت", type: "select", options: [["gasoline", "بنزین"], ["diesel", "دیزل"], ["cng", "دوگانه‌سوز"], ["hybrid", "هیبرید"], ["electric", "برقی"], ["lpg", "گاز مایع"]].map(([value, label]) => ({ value, label })) },
            { name: "transmission", label: "گیربکس", type: "select", options: [["manual", "دستی"], ["automatic", "اتوماتیک"], ["cvt", "CVT"], ["dct", "دوکلاچه"]].map(([value, label]) => ({ value, label })) },
            { name: "notes", label: "یادداشت" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
            [{ key: "wmi", header: "WMI", render: (r: any) => <b className="ltr">{r.wmi}{r.vds && <span className="font-normal"> {r.vds}</span>}</b> }, { key: "brand_name", header: "برند" }, { key: "model_name", header: "مدل", render: (r: any) => r.model_name || "—" }, bool("is_active", "وضعیت")], "", { searchPlaceholder: "WMI یا برند..." })}
        </TabsContent>
        <TabsContent value="parts">
          {crud("/vehicles/part-specs/", [{ name: "model", label: "مدل", type: "select", required: true, source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name} ${r.name}` } },
            { name: "trim", label: "تیپ (اختیاری)", type: "select", source: { endpoint: "/vehicles/trims/", label: "name" } }, { name: "engine", label: "موتور (اختیاری)", type: "select", source: { endpoint: "/vehicles/engines/", label: "name" } },
            { name: "year_from", label: "از سال", type: "number" }, { name: "year_to", label: "تا سال", type: "number" },
            { name: "category", label: "دسته", type: "select", required: true, options: [["engine", "موتور"], ["transmission", "گیربکس و انتقال قدرت"], ["brake", "ترمز"], ["suspension", "جلوبندی و تعلیق"], ["steering", "فرمان"], ["cooling", "خنک‌کاری و تهویه"], ["electrical", "برق و جرقه"], ["fuel", "سوخت‌رسانی"], ["exhaust", "اگزوز"], ["filter", "فیلترها"], ["fluid", "روغن‌ها و مایعات"], ["wheel", "چرخ و لاستیک"], ["body", "بدنه و شیشه"], ["other", "سایر"]].map(([value, label]) => ({ value, label })) },
            { name: "name", label: "نام قطعه", required: true }, { name: "oem_number", label: "کد OEM" }, { name: "quantity", label: "تعداد", type: "number", defaultValue: 1 }, { name: "spec", label: "مشخصات" },
            { name: "is_sample", label: "داده‌ی نمونه", type: "switch" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
            [{ key: "name", header: "قطعه" }, { key: "model_name", header: "مدل" }, { key: "category_display", header: "دسته", hideOnMobile: true }, { key: "oem_number", header: "OEM", render: (r: any) => <span className="ltr">{r.oem_number || "—"}</span> }, bool("is_sample", "نوع", "نمونه", "رسمی"), bool("is_active", "وضعیت")], "", { searchPlaceholder: "نام یا کد OEM..." })}
        </TabsContent>
      </Tabs>
    </>
  );
}

export function AdminMaintenanceRules() {
  return (
    <>
      <PageHeader title="قواعد سرویس دوره‌ای" description="بازه‌های سرویس هر قطعه بر اساس برند/مدل خودرو" />
      <Tabs defaultValue="rules"><TabsList><TabsTrigger value="rules">قواعد</TabsTrigger><TabsTrigger value="items">اقلام سرویس</TabsTrigger></TabsList>
        <TabsContent value="rules">{crud("/maintenance/rules/", [{ name: "item", label: "قلم سرویس", type: "select", required: true, source: { endpoint: "/maintenance/items/", label: "name" } },
          { name: "brand", label: "برند", type: "select", source: { endpoint: "/vehicles/brands/", label: "name" } }, { name: "model", label: "مدل", type: "select", source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name} ${r.name}` } },
          { name: "year_from", label: "از سال", type: "number" }, { name: "year_to", label: "تا سال", type: "number" }, { name: "mileage_interval_km", label: "بازه کیلومتری", type: "number" }, { name: "time_interval_days", label: "بازه زمانی (روز)", type: "number" },
          { name: "remind_before_km", label: "یادآوری قبل از (km)", type: "number" }, { name: "remind_before_days", label: "یادآوری قبل از (روز)", type: "number" }, { name: "notes", label: "توضیح", type: "textarea" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "item_name", header: "قلم" }, { key: "brand_name", header: "برند", render: (r: any) => r.brand_name || "همه" }, { key: "model_name", header: "مدل", render: (r: any) => r.model_name || "همه" }, { key: "mileage_interval_km", header: "هر (km)", render: (r: any) => (r.mileage_interval_km ? formatNumber(r.mileage_interval_km) : "—") },
            { key: "time_interval_days", header: "هر (روز)", render: (r: any) => (r.time_interval_days ? formatNumber(r.time_interval_days) : "—") }, bool("is_active", "وضعیت")], "")}</TabsContent>
        <TabsContent value="items">{crud("/maintenance/items/", [{ name: "name", label: "نام", required: true }, { name: "category", label: "دسته" }, { name: "description", label: "توضیح", type: "textarea" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "name", header: "نام" }, { key: "category", header: "دسته" }, bool("is_active", "وضعیت")], "")}</TabsContent>
      </Tabs>
    </>
  );
}

export function AdminServices() {
  return (
    <>
      <PageHeader title="کاتالوگ خدمات" />
      <Tabs defaultValue="s"><TabsList><TabsTrigger value="s">خدمات</TabsTrigger><TabsTrigger value="c">دسته‌ها</TabsTrigger></TabsList>
        <TabsContent value="s">{crud("/services/", [{ name: "category", label: "دسته", type: "select", required: true, source: { endpoint: "/services/categories/", label: "name" } }, { name: "name", label: "نام", required: true }, { name: "default_duration_minutes", label: "مدت پیش‌فرض (دقیقه)", type: "number" },
          { name: "maintenance_item", label: "قلم سرویس مرتبط", type: "select", source: { endpoint: "/maintenance/items/", label: "name" } }, { name: "description", label: "توضیح", type: "textarea" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "name", header: "خدمت" }, { key: "category_name", header: "دسته" }, { key: "default_duration_minutes", header: "مدت", render: (r: any) => `${formatNumber(r.default_duration_minutes)} دقیقه` }, bool("is_active", "وضعیت")], "")}</TabsContent>
        <TabsContent value="c">{crud("/services/categories/", [{ name: "name", label: "نام", required: true }, { name: "icon", label: "آیکن" }, { name: "sort", label: "ترتیب", type: "number" }, { name: "description", label: "توضیح", type: "textarea" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
          [{ key: "name", header: "نام" }, { key: "services_count", header: "خدمات", render: (r: any) => formatNumber(r.services_count) }, { key: "workshops_count", header: "تعمیرگاه‌ها", render: (r: any) => formatNumber(r.workshops_count) }, bool("is_active", "وضعیت")], "")}</TabsContent>
      </Tabs>
    </>
  );
}

export function AdminProductCategories() {
  return (
    <>
      <PageHeader title="دسته‌بندی کالا" />
      {crud("/products/categories/", [{ name: "name", label: "نام", required: true }, { name: "parent", label: "دسته والد", type: "select", source: { endpoint: "/products/categories/", label: "name" } }, { name: "icon", label: "آیکن" }, { name: "sort", label: "ترتیب", type: "number" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
        [{ key: "name", header: "نام" }, { key: "parent_name", header: "والد", render: (r: any) => r.parent_name || "—" }, { key: "products_count", header: "کالاها", render: (r: any) => formatNumber(r.products_count) }, bool("is_active", "وضعیت")], "", { paginated: false })}
    </>
  );
}

export function AdminBrands() {
  return (
    <>
      <PageHeader title="برندهای قطعه" />
      {crud("/products/brands/", [{ name: "name", label: "نام", required: true }, { name: "name_en", label: "نام لاتین" }, { name: "country", label: "کشور سازنده" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }],
        [{ key: "name", header: "نام" }, { key: "name_en", header: "لاتین", render: (r: any) => <span className="ltr">{r.name_en}</span> }, { key: "country", header: "کشور" }, { key: "products_count", header: "کالاها", render: (r: any) => formatNumber(r.products_count) }, bool("is_active", "وضعیت")], "", { paginated: false })}
    </>
  );
}

export function AdminProducts() {
  const [tab, setTab] = useState("list");
  const reports = useApi<any>(tab === "reports" ? "/admin/products/reports/" : null);
  const dup = useApi<any>(tab === "dups" ? "/admin/products/duplicates/" : null);
  return (
    <>
      <PageHeader title="نظارت بر کالاها" />
      <Tabs value={tab} onValueChange={setTab}><TabsList><TabsTrigger value="list">کالاها</TabsTrigger><TabsTrigger value="reports">گزارش‌های تخلف</TabsTrigger><TabsTrigger value="dups">کالاهای تکراری</TabsTrigger></TabsList>
        <TabsContent value="list"><ResourceList<any> endpoint="/admin/products/" searchPlaceholder="نام، SKU یا تأمین‌کننده..." filters={[{ name: "status", label: "وضعیت", options: [["pending_review", "در انتظار بررسی"], ["active", "فعال"], ["inactive", "غیرفعال"], ["rejected", "رد شده"], ["draft", "پیش‌نویس"]].map(([value, label]) => ({ value, label })) }]}
          columns={[{ key: "name", header: "کالا", render: (r: any) => <><b>{r.name}</b><span className="ltr block text-xs text-muted-foreground">{r.sku}</span></> }, { key: "supplier_name", header: "تأمین‌کننده" }, { key: "category_name", header: "دسته", hideOnMobile: true }, money("base_price", "قیمت"), status()]}
          rowActions={(r, refresh) => <>
            {r.status !== "active" && <ActionButton label="تأیید" variant="success" path={`/admin/products/${r.id}/moderate/`} body={{ status: "active" }} onDone={refresh} />}
            {r.status !== "rejected" && <ActionButton label="رد" reason="required" confirm="رد کالا" path={`/admin/products/${r.id}/moderate/`} body={(note: string) => ({ status: "rejected", note })} onDone={refresh} />}
            <ActionButton label={r.is_featured ? "حذف ویژه" : "ویژه"} path={`/admin/products/${r.id}/moderate/`} body={{ status: r.status, featured: !r.is_featured }} onDone={refresh} />
          </>} /></TabsContent>
        <TabsContent value="reports"><Card><DataTable loading={reports.isLoading} rows={Array.isArray(reports.data) ? reports.data : reports.data?.results} columns={[{ key: "product_name", header: "کالا" }, { key: "reporter_name", header: "گزارش‌دهنده" }, { key: "reason", header: "دلیل" }, { key: "description", header: "شرح", hideOnMobile: true }]}
          actions={(r: any) => <ActionButton label="رسیدگی شد" path={`/admin/products/reports/${r.id}/resolve/`} body={{}} onDone={() => reports.refetch()} />} /></Card></TabsContent>
        <TabsContent value="dups"><Card><DataTable loading={dup.isLoading} rows={(Array.isArray(dup.data) ? dup.data : dup.data?.results ?? []).map((d: any, i: number) => ({ id: i, ...d }))} columns={[{ key: "sku", header: "SKU / کد" }, { key: "count", header: "تعداد" }, { key: "names", header: "کالاها", render: (r: any) => (Array.isArray(r.names) ? r.names.join("، ") : r.name ?? "—") }]} /></Card></TabsContent>
      </Tabs>
    </>
  );
}

export function AdminCompatibility() {
  return (
    <>
      <PageHeader title="اصلاح سازگاری کالا" description="سازگاری‌های گزارش‌شده یا تأییدنشده" />
      <ResourceList<any> endpoint="/admin/compatibilities/" searchable={false} canDelete filters={[{ name: "is_verified", label: "تأیید", options: [{ value: "true", label: "تأییدشده" }, { value: "false", label: "تأییدنشده" }] }, { name: "flagged", label: "گزارش‌شده", options: [{ value: "true", label: "بله" }, { value: "false", label: "خیر" }] }]}
        columns={[{ key: "product", header: "کالا (شناسه)" }, { key: "brand_name", header: "برند" }, { key: "model_name", header: "مدل", render: (r: any) => r.model_name || "همه" }, { key: "years", header: "سال", render: (r: any) => `${r.year_from ?? "…"} تا ${r.year_to ?? "…"}` }, bool("is_verified", "تأیید", "تأییدشده", "نشده"), bool("flagged", "گزارش", "گزارش‌شده", "—")]}
        rowActions={(r, refresh) => !r.is_verified ? <ActionButton label="تأیید" variant="success" path={`/admin/compatibilities/${r.id}/verify/`} body={{}} onDone={refresh} /> : null} />
    </>
  );
}

export function AdminCorrections() {
  return (
    <>
      <PageHeader title="اصلاح سوابق سرویس" description="درخواست‌های اصلاح سوابق ثبت‌شده" />
      <ResourceList<any> endpoint="/maintenance/corrections/" searchable={false} filters={[{ name: "status", label: "وضعیت", options: [{ value: "pending", label: "در انتظار" }, { value: "approved", label: "تأیید" }, { value: "rejected", label: "رد" }] }]}
        columns={[{ key: "record_title", header: "سابقه" }, { key: "requested_by_name", header: "درخواست‌دهنده" }, { key: "reason", header: "دلیل" }, { key: "proposed_changes", header: "تغییرات پیشنهادی", hideOnMobile: true, render: (r: any) => <code className="ltr text-xs">{JSON.stringify(r.proposed_changes)}</code> }, status()]}
        rowActions={(r, refresh) => r.status === "pending" ? <>
          <ActionButton label="تأیید" variant="success" path={`/maintenance/corrections/${r.id}/review/`} body={{ approve: true }} onDone={refresh} />
          <ActionButton label="رد" reason="required" confirm="رد اصلاح" path={`/maintenance/corrections/${r.id}/review/`} body={(note: string) => ({ approve: false, note })} onDone={refresh} /></> : null} />
    </>
  );
}

export { Activity, FormBuilder, FormDialogButton, Money, api, dateTime, formatToman, DateRange };
