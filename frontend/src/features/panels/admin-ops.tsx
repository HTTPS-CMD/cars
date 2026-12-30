"use client";

import { Megaphone } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { Rating } from "@/components/shared/misc";
import { ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi } from "@/hooks/use-api";
import { api, patch, post } from "@/lib/api";
import { formatNumber, formatToman, isoDate, jDateTime } from "@/lib/format";
import { useAuth } from "@/stores/auth";

import { DateRange } from "./business";
import { DetailButton } from "./admin-core";
import { ActionButton, FormDialogButton, bool, date, dateTime, money, status } from "./kit";

/* ------------------------------------------------------------------ supervision lists */

const num = (k: string, h: string) => ({ key: k, header: h, render: (r: any) => <span className="ltr">{r[k]}</span> });

function Supervise({ title, endpoint, columns, filters, search = "جستجو..." }: { title: string; endpoint: string; columns: any[]; filters?: any[]; search?: string }) {
  return (
    <>
      <PageHeader title={title} />
      <ResourceList<any> endpoint={endpoint} columns={columns} filters={filters} searchPlaceholder={search} rowActions={(r) => <DetailButton endpoint={endpoint} id={r.id} title={`${title} — ${r.number ?? r.id}`} />} />
    </>
  );
}

export const AdminOrders = () => <Supervise title="سفارش‌های قطعه" endpoint="/admin/orders/" search="شماره، خریدار یا تأمین‌کننده..."
  filters={[{ name: "status", label: "وضعیت", options: [["awaiting_confirmation", "در انتظار تأیید"], ["confirmed", "تأیید شده"], ["shipped", "ارسال شده"], ["delivered", "تحویل شده"], ["cancelled", "لغو شده"], ["return_requested", "مرجوعی"]].map(([value, label]) => ({ value, label })) }, { name: "payment_status", label: "پرداخت", options: [{ value: "unpaid", label: "پرداخت نشده" }, { value: "paid", label: "پرداخت شده" }] }]}
  columns={[num("number", "شماره"), { key: "supplier_name", header: "تأمین‌کننده" }, { key: "buyer", header: "خریدار", render: (r: any) => r.buyer_workshop_name || r.buyer_name }, money("total", "مبلغ"), status(), dateTime("created_at", "تاریخ", true)]} />;

export const AdminAppointments = () => <Supervise title="نوبت‌ها" endpoint="/admin/appointments/" search="شماره، مشتری یا تعمیرگاه..."
  filters={[{ name: "status", label: "وضعیت", options: [["pending", "در انتظار"], ["confirmed", "تأیید شده"], ["completed", "انجام شده"], ["cancelled", "لغو شده"], ["rejected", "رد شده"], ["no_show", "عدم حضور"]].map(([value, label]) => ({ value, label })) }]}
  columns={[num("number", "شماره"), { key: "workshop_name", header: "تعمیرگاه" }, { key: "customer", header: "مشتری", render: (r: any) => r.customer?.full_name ?? "—" }, { key: "vehicle_name", header: "خودرو", hideOnMobile: true }, dateTime("starts_at", "زمان"), status()]} />;

export const AdminRepairs = () => <Supervise title="سفارش‌های تعمیر" endpoint="/admin/repairs/" search="شماره، مشتری یا تعمیرگاه..."
  columns={[num("number", "شماره"), { key: "workshop_name", header: "تعمیرگاه" }, { key: "customer_name", header: "مشتری", render: (r: any) => r.customer_name ?? r.customer?.full_name }, { key: "vehicle_name", header: "خودرو", hideOnMobile: true }, money("total", "مبلغ"), status()]} />;

export const AdminRfqs = () => <Supervise title="استعلام‌ها" endpoint="/admin/rfqs/" search="شماره یا عنوان..."
  columns={[num("number", "شماره"), { key: "title", header: "عنوان" }, { key: "workshop_name", header: "تعمیرگاه" }, { key: "quotations_count", header: "پیشنهادها", render: (r: any) => formatNumber(r.quotations_count) }, status()]} />;

/* ------------------------------------------------------------------ finance */

export function AdminPayments() {
  return <Supervise title="پرداخت‌ها" endpoint="/admin/payments/" search="شماره، مرجع یا موبایل پرداخت‌کننده..."
    filters={[{ name: "status", label: "وضعیت", options: [["pending", "در انتظار"], ["succeeded", "موفق"], ["failed", "ناموفق"], ["refunded", "بازپرداخت"], ["partially_refunded", "بازپرداخت جزئی"]].map(([value, label]) => ({ value, label })) },
      { name: "method", label: "روش", options: [["gateway", "درگاه"], ["wallet", "کیف پول"], ["cash", "نقدی"], ["card_pos", "کارتخوان"], ["bank_transfer", "انتقال بانکی"]].map(([value, label]) => ({ value, label })) }]}
    columns={[num("number", "شماره"), { key: "payer_name", header: "پرداخت‌کننده" }, { key: "purpose_display", header: "بابت", hideOnMobile: true }, money("amount", "مبلغ"), { key: "method_display", header: "روش", hideOnMobile: true }, status(), dateTime("paid_at", "تاریخ پرداخت", true)]} />;
}

export function AdminRefunds() {
  return (
    <>
      <PageHeader title="بازپرداخت‌ها" />
      <ResourceList<any> endpoint="/admin/refunds/" searchable={false} filters={[{ name: "status", label: "وضعیت", options: [{ value: "requested", label: "درخواستی" }, { value: "processed", label: "انجام‌شده" }, { value: "rejected", label: "ردشده" }] }]}
        columns={[num("number", "شماره"), num("payment_number", "پرداخت"), money("amount", "مبلغ"), { key: "reason", header: "دلیل", hideOnMobile: true }, { key: "requested_by_name", header: "درخواست‌دهنده", hideOnMobile: true }, status()]}
        rowActions={(r, refresh) => r.status === "requested" ? <>
          <ActionButton label="تأیید" variant="success" confirm="بازپرداخت انجام شود؟" path={`/admin/refunds/${r.id}/review/`} body={{ approve: true }} onDone={refresh} />
          <ActionButton label="رد" reason="required" confirm="رد بازپرداخت" path={`/admin/refunds/${r.id}/review/`} body={(note: string) => ({ approve: false, note })} onDone={refresh} /></> : null} />
    </>
  );
}

export function AdminCommissions() {
  return <Supervise title="کارمزدها" endpoint="/admin/commissions/" search="..."
    filters={[{ name: "status", label: "وضعیت", options: [{ value: "accrued", label: "ثبت‌شده" }, { value: "reversed", label: "برگشتی" }] }]}
    columns={[{ key: "owner_name", header: "از" }, { key: "ref", header: "مرجع", render: (r: any) => <span className="ltr">{r.order_number || r.repair_number || "—"}</span> }, money("base_amount", "مبنا"), { key: "rate_bp", header: "نرخ", render: (r: any) => `${formatNumber(r.rate_bp / 100)}٪` }, money("amount", "کارمزد"), status(), dateTime("created_at", "تاریخ", true)]} />;
}

export function AdminSettlements() {
  return (
    <>
      <PageHeader title="تسویه‌ها" description="تسویه درآمد تأمین‌کنندگان و تعمیرگاه‌ها" actions={<ActionButton label="اجرای تسویه خودکار" variant="outline" size="default" confirm="تسویه خودکار برای همه موجودی‌های واجد شرایط اجرا شود؟" path="/admin/settlements/run/" body={{}} onDone={() => window.location.reload()} />} />
      <ResourceList<any> endpoint="/admin/settlements/" searchable={false} filters={[{ name: "status", label: "وضعیت", options: [["pending", "در انتظار"], ["processing", "در حال انجام"], ["paid", "پرداخت‌شده"], ["failed", "ناموفق"], ["cancelled", "لغو"]].map(([value, label]) => ({ value, label })) }]}
        columns={[num("number", "شماره"), { key: "owner_name", header: "ذی‌نفع" }, money("amount", "مبلغ"), { key: "iban_masked", header: "شبا", hideOnMobile: true, render: (r: any) => <span className="ltr">{r.iban_masked}</span> }, { key: "bank_reference", header: "پیگیری بانکی", hideOnMobile: true, render: (r: any) => r.bank_reference || "—" }, status()]}
        rowActions={(r, refresh) => ["pending", "processing"].includes(r.status) ? <>
          {r.status === "pending" && <ActionButton label="در حال انجام" path={`/admin/settlements/${r.id}/mark/`} body={{ status: "processing" }} onDone={refresh} />}
          <FormDialogButton label="پرداخت شد" title="ثبت پرداخت تسویه" path={`/admin/settlements/${r.id}/mark/`} fields={[{ name: "bank_reference", label: "شماره پیگیری بانکی", required: true }, { name: "note", label: "توضیح" }]} transform={(b) => ({ ...b, status: "paid" })} onDone={refresh} variant="success" />
          <ActionButton label="ناموفق" reason="required" confirm="ثبت ناموفق بودن تسویه" path={`/admin/settlements/${r.id}/mark/`} body={(note: string) => ({ status: "failed", note })} onDone={refresh} /></> : null} />
    </>
  );
}

export function AdminWallets() {
  const rec = useApi<any>("/admin/wallets/reconciliation/");
  const [txOf, setTxOf] = useState<number | null>(null);
  const tx = useApi<any>(txOf ? `/admin/wallets/${txOf}/transactions/` : null);
  const isAdmin = !!useAuth((s) => s.user)?.roles.includes("admin");
  return (
    <>
      <PageHeader title="کیف پول و تطبیق" />
      <Card className="mb-6"><CardHeader><CardTitle>تطبیق مالی</CardTitle>{rec.data && <StatusBadge status={rec.data.ok ? "ok" : "failed"} label={rec.data.ok ? "بدون مغایرت" : "مغایرت دارد"} />}</CardHeader><CardContent>
        {rec.isLoading ? <LoadingBlock rows={1} /> : rec.error ? <ErrorState message={(rec.error as Error).message} /> : <KeyValue items={[["کیف پول‌های بررسی‌شده", formatNumber(rec.data.wallets_checked)], ["مغایرت کیف پول", formatNumber(rec.data.wallet_issues.length)], ["مغایرت فاکتور", formatNumber(rec.data.invoice_issues.length)]]} />}
      </CardContent></Card>
      <ResourceList<any> endpoint="/admin/wallets/" searchable={false} filters={[{ name: "owner_type", label: "نوع", options: [{ value: "user", label: "کاربر" }, { value: "workshop", label: "تعمیرگاه" }, { value: "supplier", label: "تأمین‌کننده" }, { value: "platform", label: "پلتفرم" }] }]}
        columns={[{ key: "id", header: "شناسه", render: (r: any) => `#${r.id}` }, { key: "owner_type", header: "نوع" }, money("balance", "موجودی"), bool("is_frozen", "وضعیت", "مسدود", "فعال")]}
        rowActions={(r, refresh) => <>
          <Button size="sm" variant="outline" onClick={() => setTxOf(r.id)}>تراکنش‌ها</Button>
          {isAdmin && <>
            <FormDialogButton label="تعدیل" title="تعدیل دستی کیف پول" path={`/admin/wallets/${r.id}/adjust/`} onDone={refresh} fields={[{ name: "kind", label: "نوع", type: "select", required: true, options: [{ value: "credit", label: "واریز" }, { value: "debit", label: "برداشت" }] }, { name: "amount", label: "مبلغ", type: "money", required: true }, { name: "reason", label: "دلیل", type: "textarea", required: true }]} />
            <ActionButton label={r.is_frozen ? "رفع مسدودی" : "مسدودسازی"} confirm={r.is_frozen ? "کیف پول از مسدودی خارج شود؟" : "کیف پول مسدود شود؟"} path={`/admin/wallets/${r.id}/freeze/`} body={{ frozen: !r.is_frozen }} onDone={refresh} /></>}
        </>} />
      <Dialog open={!!txOf} onOpenChange={(o) => !o && setTxOf(null)}><DialogContent title={`تراکنش‌های کیف پول #${txOf}`} size="xl">
        <DataTable dense loading={tx.isLoading} rows={Array.isArray(tx.data) ? tx.data : tx.data?.results} columns={[dateTime("created_at", "زمان"), { key: "kind_display", header: "نوع" }, { key: "reason_display", header: "بابت" }, money("amount", "مبلغ"), money("balance_after", "مانده"), { key: "description", header: "شرح", hideOnMobile: true }]} /></DialogContent></Dialog>
    </>
  );
}

export function AdminSubscriptions() {
  const planFields: FieldDef[] = [{ name: "code", label: "کد", required: true }, { name: "name", label: "نام", required: true }, { name: "audience", label: "مخاطب", type: "select", required: true, options: [{ value: "workshop", label: "تعمیرگاه" }, { value: "supplier", label: "تأمین‌کننده" }] },
    { name: "price", label: "قیمت", type: "money", required: true }, { name: "duration_days", label: "مدت (روز)", type: "number", required: true }, { name: "max_branches", label: "حداکثر شعبه", type: "number" }, { name: "max_staff", label: "حداکثر کارمند", type: "number" },
    { name: "max_products", label: "حداکثر کالا", type: "number" }, { name: "commission_discount_bp", label: "تخفیف کارمزد (صدم درصد)", type: "number" }, { name: "featured_listing", label: "نمایش ویژه", type: "switch" }, { name: "features", label: "امکانات (با ویرگول جدا کنید)", type: "tags" },
    { name: "description", label: "توضیح", type: "textarea" }, { name: "sort", label: "ترتیب", type: "number" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }];
  return (
    <>
      <PageHeader title="اشتراک‌ها" />
      <Tabs defaultValue="plans"><TabsList><TabsTrigger value="plans">پلن‌ها</TabsTrigger><TabsTrigger value="subs">اشتراک‌های فعال</TabsTrigger></TabsList>
        <TabsContent value="plans"><ResourceList<any> endpoint="/admin/plans/" fields={planFields} createTitle="پلن جدید" canDelete deleteLabel="پلن غیرفعال شود؟" searchable={false} paginated={false}
          columns={[{ key: "name", header: "نام" }, { key: "audience_display", header: "مخاطب" }, money("price", "قیمت"), { key: "duration_days", header: "مدت", render: (r: any) => `${formatNumber(r.duration_days)} روز` }, bool("is_active", "وضعیت")]} /></TabsContent>
        <TabsContent value="subs"><ResourceList<any> endpoint="/admin/subscriptions/" searchable={false} filters={[{ name: "status", label: "وضعیت", options: [{ value: "active", label: "فعال" }, { value: "expired", label: "منقضی" }, { value: "pending_payment", label: "در انتظار پرداخت" }, { value: "cancelled", label: "لغو" }] }]}
          columns={[{ key: "owner_name", header: "مشترک" }, { key: "plan", header: "پلن", render: (r: any) => r.plan?.name }, date("starts_at", "شروع"), date("ends_at", "پایان"), status()]} /></TabsContent>
      </Tabs>
    </>
  );
}

/* ------------------------------------------------------------------ support */

export function AdminTickets() {
  return (
    <>
      <PageHeader title="تیکت‌های پشتیبانی" />
      <ResourceList<any> endpoint="/admin/tickets/" searchPlaceholder="شماره، موضوع یا موبایل..." rowHref={(r) => `/admin/tickets/${r.id}`}
        filters={[{ name: "status", label: "وضعیت", options: [["open", "باز"], ["in_progress", "در حال بررسی"], ["waiting_user", "منتظر کاربر"], ["resolved", "حل‌شده"], ["closed", "بسته"]].map(([value, label]) => ({ value, label })) }, { name: "priority", label: "اولویت", options: [{ value: "low", label: "کم" }, { value: "normal", label: "عادی" }, { value: "high", label: "بالا" }, { value: "urgent", label: "فوری" }] }]}
        columns={[num("number", "شماره"), { key: "subject", header: "موضوع" }, { key: "user_name", header: "کاربر", hideOnMobile: true }, { key: "category_display", header: "دسته", hideOnMobile: true }, { key: "priority_display", header: "اولویت" }, status(), { key: "assigned_to_name", header: "مسئول", hideOnMobile: true, render: (r: any) => r.assigned_to_name || "—" }]} />
    </>
  );
}

export function AdminDisputes() {
  const agents = useApi<any[]>("/admin/tickets/agents/");
  return (
    <>
      <PageHeader title="اختلافات" />
      <ResourceList<any> endpoint="/admin/disputes/" searchPlaceholder="شماره..." filters={[{ name: "status", label: "وضعیت", options: [["open", "باز"], ["under_review", "در حال بررسی"], ["resolved", "حل‌شده"], ["rejected", "ردشده"]].map(([value, label]) => ({ value, label })) }]}
        columns={[num("number", "شماره"), { key: "kind_display", header: "نوع" }, { key: "raised_by_name", header: "شاکی" }, { key: "against", header: "علیه", hideOnMobile: true }, money("amount", "مبلغ"), status(), { key: "description", header: "شرح", hideOnMobile: true, render: (r: any) => <span className="line-clamp-2">{r.description}</span> }]}
        rowActions={(r, refresh) => !["resolved", "rejected"].includes(r.status) ? <>
          <DetailButton endpoint="/admin/disputes/" id={r.id} title={`اختلاف ${r.number}`} />
          {r.status === "open" && <ActionButton label="شروع بررسی" path={`/admin/disputes/${r.id}/act/`} body={{ action: "review" }} onDone={refresh} />}
          <FormDialogButton label="ارجاع" title="ارجاع اختلاف" path={`/admin/disputes/${r.id}/act/`} onDone={refresh} fields={[{ name: "assigned_to", label: "مسئول", type: "select", required: true, options: (agents.data ?? []).map((a) => ({ value: a.id, label: `${a.first_name} ${a.last_name}`.trim() || `#${a.id}` })) }]} transform={(b) => ({ ...b, action: "assign" })} />
          <FormDialogButton label="یادداشت" title="یادداشت داخلی" path={`/admin/disputes/${r.id}/act/`} onDone={refresh} fields={[{ name: "note", label: "یادداشت", type: "textarea", required: true }]} transform={(b) => ({ ...b, action: "note", is_internal: true })} />
          <ActionButton label="حل شد" variant="success" reason="required" confirm="شرح تصمیم نهایی" path={`/admin/disputes/${r.id}/act/`} body={(note: string) => ({ action: "resolve", note })} onDone={refresh} />
          <ActionButton label="رد" reason="required" confirm="شرح دلیل رد" path={`/admin/disputes/${r.id}/act/`} body={(note: string) => ({ action: "reject", note })} onDone={refresh} /></> : <DetailButton endpoint="/admin/disputes/" id={r.id} title={`اختلاف ${r.number}`} />} />
    </>
  );
}

export function AdminReviews() {
  const reports = useApi<any>("/admin/reviews/reports/");
  return (
    <>
      <PageHeader title="نظارت بر نظرات" />
      <Tabs defaultValue="all"><TabsList><TabsTrigger value="all">همه نظرات</TabsTrigger><TabsTrigger value="rep">گزارش‌ها{reports.data?.length ? ` (${formatNumber(reports.data.length)})` : ""}</TabsTrigger></TabsList>
        <TabsContent value="all"><ResourceList<any> endpoint="/admin/reviews/" searchPlaceholder="متن نظر..." filters={[{ name: "status", label: "وضعیت", options: [{ value: "published", label: "منتشرشده" }, { value: "hidden", label: "مخفی" }, { value: "pending", label: "در انتظار" }] }, { name: "rating", label: "امتیاز", options: [1, 2, 3, 4, 5].map((n) => ({ value: n, label: String(n) })) }]}
          columns={[{ key: "author_name", header: "نویسنده" }, { key: "target_name", header: "مورد" }, { key: "rating", header: "امتیاز", render: (r: any) => <Rating value={r.rating} /> }, { key: "comment", header: "نظر", render: (r: any) => <span className="line-clamp-2">{r.comment}</span> }, status()]}
          rowActions={(r, refresh) => r.status === "published" ? <ActionButton label="مخفی‌سازی" confirm="نظر مخفی شود؟" path={`/admin/reviews/${r.id}/moderate/`} body={{ status: "hidden" }} onDone={refresh} /> : <ActionButton label="انتشار" path={`/admin/reviews/${r.id}/moderate/`} body={{ status: "published" }} onDone={refresh} />} /></TabsContent>
        <TabsContent value="rep"><Card><DataTable loading={reports.isLoading} rows={Array.isArray(reports.data) ? reports.data : []} columns={[{ key: "review_comment", header: "نظر گزارش‌شده", render: (r: any) => <span className="line-clamp-2">{r.review_comment}</span> }, { key: "reason", header: "دلیل گزارش" }, dateTime("created_at", "تاریخ")]}
          actions={(r: any) => <><ActionButton label="مخفی‌سازی نظر" confirm="نظر مخفی شود؟" path={`/admin/reviews/${r.review}/moderate/`} body={{ status: "hidden" }} onDone={() => reports.refetch()} /></>} /></Card></TabsContent>
      </Tabs>
    </>
  );
}

/* ------------------------------------------------------------------ system */

export function AdminNotifications() {
  const [roleOpt, setRole] = useState("");
  return (
    <>
      <PageHeader title="اعلان‌ها و قالب‌ها" />
      <div className="space-y-6">
        <Card><CardHeader><CardTitle><Megaphone className="ml-1 inline h-4 w-4" /> ارسال اعلان همگانی</CardTitle></CardHeader><CardContent>
          <FormBuilder submitText="ارسال به کاربران" fields={[{ name: "role", label: "گروه مخاطب", type: "select", options: [["customer", "مشتریان"], ["mechanic", "مکانیک‌ها"], ["workshop_owner", "مالکان تعمیرگاه"], ["supplier", "تأمین‌کنندگان"]].map(([value, label]) => ({ value, label })), placeholder: "همه کاربران فعال" },
            { name: "title", label: "عنوان", required: true }, { name: "body", label: "متن", type: "textarea", required: true, full: true }, { name: "sms", label: "ارسال پیامک هم‌زمان", type: "switch" }]}
            onSubmit={async (b) => { try { const r = await post("/admin/broadcast/", b); toast.success(`برای ${formatNumber(r.recipients)} کاربر ارسال شد.`); setRole(b.role ?? ""); } catch (e: any) { toast.error(e.message); throw e; } }} />
          <span className="hidden">{roleOpt}</span>
        </CardContent></Card>
        <ResourceList<any> title="قالب‌های اعلان" endpoint="/admin/templates/" searchable={false} paginated={false} createTitle="قالب جدید" canDelete
          fields={[{ name: "code", label: "کد", required: true }, { name: "type", label: "نوع", required: true }, { name: "title", label: "عنوان", required: true }, { name: "body", label: "متن", type: "textarea", required: true, help: "از {متغیر} برای مقادیر پویا استفاده کنید." }, { name: "sms_body", label: "متن پیامک", type: "textarea" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }]}
          columns={[{ key: "code", header: "کد", render: (r: any) => <span className="ltr">{r.code}</span> }, { key: "type", header: "نوع" }, { key: "title", header: "عنوان" }, bool("is_active", "وضعیت")]} />
      </div>
    </>
  );
}

export function AdminSmsLogs() {
  return (
    <>
      <PageHeader title="گزارش پیامک" />
      <ResourceList<any> endpoint="/admin/sms-logs/" searchable={false} filters={[{ name: "status", label: "وضعیت", options: [["queued", "در صف"], ["sent", "ارسال‌شده"], ["failed", "ناموفق"], ["gave_up", "رها‌شده"]].map(([value, label]) => ({ value, label })) }]}
        columns={[{ key: "phone_masked", header: "گیرنده", render: (r: any) => <span className="ltr">{r.phone_masked}</span> }, { key: "category", header: "نوع", hideOnMobile: true }, { key: "text", header: "متن", render: (r: any) => <span className="line-clamp-1">{r.text}</span> }, { key: "attempts", header: "تلاش", render: (r: any) => `${formatNumber(r.attempts)}/${formatNumber(r.max_attempts)}` }, status(), { key: "error", header: "خطا", hideOnMobile: true, render: (r: any) => r.error || "—" }]}
        rowActions={(r, refresh) => ["failed", "gave_up"].includes(r.status) ? <ActionButton label="تلاش مجدد" path={`/admin/sms-logs/${r.id}/retry/`} body={{}} onDone={refresh} /> : null} />
    </>
  );
}

export function AdminPromotions() {
  return (
    <>
      <PageHeader title="تخفیف و کمپین سراسری" description="کدهای تخفیف ثبت‌شده در پلتفرم" />
      <ResourceList<any> endpoint="/promotions/coupons/" searchPlaceholder="کد..." createTitle="کد تخفیف سراسری" canDelete
        fields={[{ name: "code", label: "کد", required: true }, { name: "title", label: "عنوان", required: true }, { name: "discount_type", label: "نوع", type: "select", required: true, options: [{ value: "percent", label: "درصدی" }, { value: "fixed", label: "مبلغ ثابت" }] }, { name: "value", label: "مقدار", type: "number", required: true },
          { name: "max_discount", label: "سقف تخفیف", type: "money" }, { name: "min_purchase", label: "حداقل خرید", type: "money" }, { name: "starts_at", label: "شروع", type: "datetime" }, { name: "ends_at", label: "پایان", type: "datetime" }, { name: "usage_limit", label: "سقف استفاده", type: "number" }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true }]}
        columns={[{ key: "code", header: "کد", render: (r: any) => <b className="ltr">{r.code}</b> }, { key: "issuer_name", header: "صادرکننده" }, { key: "value", header: "تخفیف", render: (r: any) => (r.discount_type === "percent" ? `${formatNumber(r.value)}٪` : formatToman(r.value)) }, { key: "used_count", header: "استفاده", render: (r: any) => formatNumber(r.used_count) }, bool("is_active", "وضعیت")]} />
    </>
  );
}

export function AdminReports() {
  const [r, setR] = useState<[string, string]>(() => { const d = new Date(); d.setDate(d.getDate() - 30); return [isoDate(d), isoDate()]; });
  const q = useApi<any>("/admin/reports/", { date_from: r[0], date_to: r[1] });
  const LABEL: Record<string, string> = { new_users: "کاربران جدید", orders: "سفارش‌ها", gmv: "حجم فروش", payments: "پرداخت‌ها", appointments: "نوبت‌ها", commission: "کارمزد" };
  const money_ = new Set(["gmv", "payments", "commission"]);
  const [metric, setMetric] = useState("gmv");
  return (
    <>
      <PageHeader title="گزارش‌های پلتفرم" actions={<DateRange from={r[0]} to={r[1]} onChange={(f, t) => setR([f, t])} />} />
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : !q.data ? <LoadingBlock rows={6} /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">{Object.keys(LABEL).map((k) => (
            <button key={k} onClick={() => setMetric(k)} className={`cursor-pointer rounded-xl border p-4 text-right ${metric === k ? "border-primary bg-primary-soft" : "bg-card"}`}>
              <p className="text-xs text-muted-foreground">{LABEL[k]}</p><p className="mt-1 text-lg font-bold tabular-nums">{money_.has(k) ? formatToman(q.data.totals[k] ?? 0) : formatNumber(q.data.totals[k] ?? 0)}</p></button>))}</div>
          <Card><CardHeader><CardTitle>روند {LABEL[metric]}</CardTitle></CardHeader><CardContent><TrendLazy data={q.data.days} metric={metric} money={money_.has(metric)} name={LABEL[metric]} /></CardContent></Card>
          <Card><DataTable dense rows={[...q.data.days].reverse().map((d: any) => ({ id: d.date, ...d }))} columns={[{ key: "date", header: "تاریخ", render: (d: any) => jDateTime(d.date).split(" — ")[0] }, ...Object.keys(LABEL).map((k) => ({ key: k, header: LABEL[k], render: (d: any) => (money_.has(k) ? formatToman(d[k] ?? 0, false) : formatNumber(d[k] ?? 0)) }))]} /></Card>
        </div>
      )}
    </>
  );
}

import { TrendChart } from "@/components/charts/charts";

function TrendLazy({ data, metric, money, name }: { data: any[]; metric: string; money: boolean; name: string }) {
  return <TrendChart data={data.map((d) => ({ date: d.date, value: d[metric] ?? 0 }))} money={money} name={name} />;
}

export function AdminAuditLogs() {
  const [r, setR] = useState<[string, string]>(["", ""]);
  return (
    <>
      <PageHeader title="لاگ ممیزی" description="تمام اقدامات حساس ثبت‌شده در سامانه" actions={<DateRange from={r[0]} to={r[1]} onChange={(f, t) => setR([f, t])} />} />
      <ResourceList<any> endpoint="/admin/audit-logs/" params={{ date_from: r[0] || undefined, date_to: r[1] || undefined }} searchPlaceholder="اقدام، موجودیت یا یادداشت..."
        columns={[dateTime("created_at", "زمان"), { key: "actor_name", header: "عامل" }, { key: "action", header: "اقدام", render: (r: any) => <span className="ltr">{r.action}</span> }, { key: "entity", header: "موجودیت", hideOnMobile: true, render: (r: any) => <span className="ltr">{r.entity_type}#{r.entity_id}</span> },
          { key: "changes", header: "تغییرات", hideOnMobile: true, render: (r: any) => <code className="ltr line-clamp-1 max-w-xs text-xs">{r.changes ? JSON.stringify(r.changes) : "—"}</code> }, { key: "ip_address", header: "IP", hideOnMobile: true, render: (r: any) => <span className="ltr">{r.ip_address || "—"}</span> }]} />
    </>
  );
}

export { AdminSettings } from "./admin-settings";

export { api };
