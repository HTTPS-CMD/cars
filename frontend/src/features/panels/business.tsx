"use client";

import { BadgePercent, Banknote, CheckCircle2, Plus, Send } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { BarList, Donut, TrendChart } from "@/components/charts/charts";
import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { Money, Rating } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { PayDialog } from "@/features/finance/buyer";
import { useApi } from "@/hooks/use-api";
import { api, patch, post } from "@/lib/api";
import { formatNumber, formatToman, isoDate, jDate, jDateTime } from "@/lib/format";

import { ActionButton, FormDialogButton, ListPage, bool, date, dateTime, money, status } from "./kit";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

/* ------------------------------------------------------------------ subscription */

export function SubscriptionPage() {
  const q = useApi<any>("/subscriptions/me/");
  const [busy, setBusy] = useState<number | null>(null);
  const [invoice, setInvoice] = useState<number | null>(null);
  const inv = useApi<any>(invoice ? `/finance/invoices/${invoice}/` : null);
  if (q.isLoading) return <LoadingBlock />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const d = q.data;
  const buy = async (plan: number) => {
    setBusy(plan);
    try {
      const r = await post("/subscriptions/me/", { plan });
      toast.success("اشتراک ثبت شد.");
      if (r.invoice) setInvoice(r.invoice);
      q.refetch();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(null);
    }
  };
  return (
    <>
      <PageHeader title="اشتراک" description="پلن فعلی و ارتقای اشتراک کسب‌وکار" />
      <div className="space-y-6">
        <Card><CardHeader><CardTitle>پلن فعلی</CardTitle></CardHeader><CardContent>
          {d.current ? <KeyValue items={[["پلن", d.current.plan.name], ["وضعیت", <StatusBadge key="s" status={d.current.status} label={d.current.status_display} />], ["شروع", jDate(d.current.starts_at)], ["پایان", jDate(d.current.ends_at)]]} />
            : <p className="text-sm text-muted-foreground">اشتراک فعالی ندارید؛ از پلن رایگان استفاده می‌کنید.</p>}
          {invoice && inv.data && inv.data.balance_due > 0 && <div className="mt-4 flex items-center gap-3 rounded-lg bg-warning-soft p-3 text-sm"><span>فاکتور اشتراک در انتظار پرداخت است.</span><PayDialog target={{ invoice: inv.data.id }} amount={inv.data.balance_due} onPaid={() => { q.refetch(); inv.refetch(); }} /></div>}
        </CardContent></Card>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {d.plans.map((p: any) => (
            <Card key={p.id} className={d.current?.plan?.id === p.id ? "border-primary" : ""}>
              <CardHeader><CardTitle>{p.name}</CardTitle>{d.current?.plan?.id === p.id && <Badge tone="primary">فعلی</Badge>}</CardHeader>
              <CardContent className="space-y-3 text-sm">
                <p className="text-2xl font-bold">{p.price ? formatToman(p.price) : "رایگان"}<span className="text-xs font-normal text-muted-foreground"> / {formatNumber(p.duration_days)} روز</span></p>
                <p className="text-muted-foreground">{p.description}</p>
                <ul className="space-y-1">{(p.features ?? []).map((f: string) => <li key={f} className="flex gap-1.5"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />{f}</li>)}</ul>
                <Button className="w-full" variant={d.current?.plan?.id === p.id ? "outline" : "default"} loading={busy === p.id} onClick={() => buy(p.id)}>{d.current?.plan?.id === p.id ? "تمدید" : "انتخاب پلن"}</Button>
              </CardContent>
            </Card>
          ))}
        </div>
        <Card><CardHeader><CardTitle>سابقه اشتراک‌ها</CardTitle></CardHeader>
          <DataTable rows={d.history} columns={[{ key: "plan", header: "پلن", render: (r: any) => r.plan.name }, date("starts_at", "شروع"), date("ends_at", "پایان"), status()]} /></Card>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ reviews + warranty claims */

export function ReceivedReviews() {
  const [resp, setResp] = useState<{ id: number; text: string } | null>(null);
  return (
    <>
      <PageHeader title="نظرات و گارانتی" description="نظرات مشتریان و درخواست‌های گارانتی" />
      <div className="space-y-6">
        <ResourceList<any> title="نظرات دریافتی" endpoint="/reviews/" params={{ received: 1 }} searchable={false}
          columns={[{ key: "author_name", header: "مشتری" }, { key: "rating", header: "امتیاز", render: (r: any) => <Rating value={r.rating} /> },
            { key: "comment", header: "نظر", render: (r: any) => <span className="line-clamp-3">{r.comment}</span> }, { key: "response", header: "پاسخ شما", hideOnMobile: true, render: (r: any) => r.response || "—" },
            date("created_at", "تاریخ")]}
          rowActions={(r, refresh) => (
            resp && resp.id === r.id ? (
              <div className="flex w-full gap-1.5"><Input aria-label="پاسخ" value={resp.text} onChange={(e) => setResp({ id: r.id, text: e.target.value })} />
                <Button size="sm" onClick={() => post(`/reviews/${r.id}/respond/`, { response: resp?.text }).then(() => { toast.success("پاسخ ثبت شد."); setResp(null); refresh(); }).catch((e) => toast.error(e.message))}><Send /></Button></div>
            ) : <Button size="sm" variant="outline" onClick={() => setResp({ id: r.id, text: r.response ?? "" })}>{r.response ? "ویرایش پاسخ" : "پاسخ"}</Button>
          )} />
        <WarrantyClaims />
      </div>
    </>
  );
}

export function WarrantyClaims() {
  return (
    <ResourceList<any> title="درخواست‌های گارانتی" endpoint="/warranties/claims/" searchable={false}
          columns={[{ key: "claimant_name", header: "مشتری" }, { key: "covered_item", header: "مورد", render: (r: any) => r.covered_item ?? r.warranty } as any, { key: "description", header: "شرح", render: (r: any) => <span className="line-clamp-2">{r.description}</span> },
            status(), date("created_at", "تاریخ")]}
          rowActions={(r, refresh) => ["submitted", "under_review"].includes(r.status) ? (
            <>
              <ActionButton label="تأیید" variant="success" reason="optional" confirm="تأیید درخواست گارانتی" path={`/warranties/claims/${r.id}/review/`} body={(resolution: string) => ({ status: "approved", resolution })} onDone={refresh} />
              <ActionButton label="رد" reason="required" confirm="رد درخواست گارانتی" path={`/warranties/claims/${r.id}/review/`} body={(resolution: string) => ({ status: "rejected", resolution })} onDone={refresh} />
            </>) : r.status === "approved" ? <ActionButton label="حل شد" reason="optional" confirm="ثبت حل‌شدن" path={`/warranties/claims/${r.id}/review/`} body={(resolution: string) => ({ status: "resolved", resolution })} onDone={refresh} /> : null} />
  );
}

/* ------------------------------------------------------------------ marketing (coupons + campaigns) */

const COUPON_FIELDS: FieldDef[] = [
  { name: "code", label: "کد تخفیف", required: true, help: "حروف لاتین و عدد" }, { name: "title", label: "عنوان", required: true },
  { name: "discount_type", label: "نوع تخفیف", type: "select", required: true, options: [{ value: "percent", label: "درصدی" }, { value: "fixed", label: "مبلغ ثابت" }] },
  { name: "value", label: "مقدار", type: "number", required: true }, { name: "max_discount", label: "سقف تخفیف", type: "money" }, { name: "min_purchase", label: "حداقل خرید", type: "money" },
  { name: "starts_at", label: "شروع", type: "datetime" }, { name: "ends_at", label: "پایان", type: "datetime" },
  { name: "usage_limit", label: "سقف کل استفاده", type: "number" }, { name: "per_user_limit", label: "سقف برای هر کاربر", type: "number", defaultValue: 1 }, { name: "is_active", label: "فعال", type: "switch", defaultValue: true },
];

export function MarketingPage({ campaigns = true }: { campaigns?: boolean }) {
  return (
    <>
      <PageHeader title="تخفیف و کمپین" description="کدهای تخفیف خود را بسازید و برای مشتریان کمپین ارسال کنید." />
      <div className="space-y-6">
        <ResourceList<any> title="کدهای تخفیف" endpoint="/promotions/coupons/" fields={COUPON_FIELDS} createTitle="کد تخفیف جدید" canDelete searchPlaceholder="کد..."
          columns={[{ key: "code", header: "کد", render: (r: any) => <b className="ltr">{r.code}</b> }, { key: "title", header: "عنوان", hideOnMobile: true },
            { key: "value", header: "تخفیف", render: (r: any) => r.discount_type === "percent" ? `${formatNumber(r.value)}٪` : formatToman(r.value) },
            { key: "used_count", header: "استفاده", render: (r: any) => `${formatNumber(r.used_count)}${r.usage_limit ? ` / ${formatNumber(r.usage_limit)}` : ""}` }, date("ends_at", "انقضا", true), bool("is_active", "وضعیت")]} />
        {campaigns && (
          <ResourceList<any> title="کمپین‌های پیامی" endpoint="/promotions/campaigns/" searchable={false} createTitle="کمپین جدید" canDelete
            fields={[{ name: "title", label: "عنوان", required: true }, { name: "message", label: "متن پیام", type: "textarea", required: true },
              { name: "coupon", label: "کد تخفیف همراه", type: "select", source: { endpoint: "/promotions/coupons/", label: "code" } },
              { name: "audience", label: "مخاطبان", type: "select", required: true, defaultValue: "all_customers", options: [{ value: "all_customers", label: "همه مشتریان" }, { value: "vip", label: "مشتریان ویژه" }, { value: "inactive", label: "مشتریان غیرفعال (۹۰ روز)" }] },
              { name: "send_sms", label: "ارسال پیامک", type: "switch" }]}
            columns={[{ key: "title", header: "عنوان" }, { key: "audience_display", header: "مخاطب" }, { key: "recipients_count", header: "گیرندگان", render: (r: any) => formatNumber(r.recipients_count) }, status(), dateTime("sent_at", "ارسال", true)]}
            rowActions={(r, refresh) => r.status === "draft" ? <ActionButton label="ارسال" variant="default" icon={<Send />} confirm="کمپین برای مخاطبان ارسال شود؟" path={`/promotions/campaigns/${r.id}/send/`} onDone={refresh} success="کمپین ارسال شد." /> : null} />
        )}
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ financial reports */

export function DateRange({ from, to, onChange }: { from: string; to: string; onChange: (f: string, t: string) => void }) {
  return (
    <div className="flex flex-wrap items-end gap-2">
      <div><Label htmlFor="df">از</Label><JalaliDateInput id="df" value={from} onChange={(v) => onChange(v, to)} className="w-40" /></div>
      <div><Label htmlFor="dt">تا</Label><JalaliDateInput id="dt" value={to} onChange={(v) => onChange(from, v)} className="w-40" /></div>
    </div>
  );
}

function monthAgo() {
  const d = new Date();
  d.setDate(d.getDate() - 30);
  return isoDate(d);
}

export function WorkshopFinancials() {
  const [r, setR] = useState<[string, string]>([monthAgo(), isoDate()]);
  const q = useApi<any>("/workshops/me/financials/", { date_from: r[0], date_to: r[1] });
  return (
    <>
      <PageHeader title="گزارش مالی" description="درآمد، هزینه و سود تعمیرگاه" actions={<DateRange from={r[0]} to={r[1]} onChange={(f, t) => setR([f, t])} />} />
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : !q.data ? <LoadingBlock rows={6} /> : (() => {
        const d = q.data;
        return (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {[["درآمد صورت‌حساب‌شده", d.revenue.total_billed], ["وصول‌شده", d.revenue.collected], ["هزینه‌ها", d.expenses.total], ["سود", d.profit], ["دستمزد", d.revenue.labor], ["قطعات", d.revenue.parts],
                ["مطالبات از مشتریان", d.customer_debts], ["بدهی به تأمین‌کنندگان", d.supplier_debts]].map(([l, v]) => (
                <Card key={l as string} className="p-4"><p className="text-xs text-muted-foreground">{l}</p><p className="mt-1 text-lg font-bold tabular-nums">{formatToman(v as number)}</p></Card>))}
            </div>
            <Card><CardHeader><CardTitle>روند دریافتی</CardTitle></CardHeader><CardContent><TrendChart data={d.series} name="دریافتی" /></CardContent></Card>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card><CardHeader><CardTitle>درآمد بر اساس خدمت</CardTitle></CardHeader><CardContent><BarList data={(d.by_service ?? []).filter((s: any) => s.name).map((s: any) => ({ label: s.name, value: s.total }))} /></CardContent></Card>
              <Card><CardHeader><CardTitle>هزینه‌ها بر اساس دسته</CardTitle></CardHeader><CardContent><Donut data={(d.expenses.by_category ?? []).map((c: any) => ({ label: EXPENSE_FA[c.category] ?? c.category, value: c.total }))} /></CardContent></Card>
            </div>
          </div>
        );
      })()}
      <div className="mt-6">
        <ResourceList<any> title="هزینه‌های ثبت‌شده" endpoint="/workshops/me/expenses/" searchable={false} createTitle="ثبت هزینه" canDelete
          fields={[{ name: "category", label: "دسته", type: "select", required: true, options: Object.entries(EXPENSE_FA).map(([value, label]) => ({ value, label })) },
            { name: "amount", label: "مبلغ", type: "money", required: true }, { name: "date", label: "تاریخ", type: "date", required: true, defaultValue: isoDate() },
            { name: "method", label: "روش پرداخت", type: "select", defaultValue: "cash", options: [{ value: "cash", label: "نقدی" }, { value: "card", label: "کارتخوان" }, { value: "transfer", label: "انتقال بانکی" }, { value: "online", label: "آنلاین" }] },
            { name: "branch", label: "شعبه", type: "select", source: { endpoint: "/workshops/me/branches/", label: "name" } }, { name: "description", label: "توضیحات", type: "textarea" }]}
          filters={[{ name: "category", label: "دسته", options: Object.entries(EXPENSE_FA).map(([value, label]) => ({ value, label })) }]}
          columns={[{ key: "category_display", header: "دسته" }, money("amount", "مبلغ"), { key: "method_display", header: "روش", hideOnMobile: true }, date("date", "تاریخ"), { key: "description", header: "توضیحات", hideOnMobile: true }]} />
      </div>
    </>
  );
}

const EXPENSE_FA: Record<string, string> = { rent: "اجاره", salary: "حقوق و دستمزد", utilities: "قبوض", parts: "خرید قطعه", tools: "ابزار و تجهیزات", marketing: "تبلیغات", tax: "مالیات و عوارض", other: "سایر" };

export function SupplierFinancials() {
  const [r, setR] = useState<[string, string]>([monthAgo(), isoDate()]);
  const q = useApi<any>("/suppliers/me/financials/", { date_from: r[0], date_to: r[1] });
  return (
    <>
      <PageHeader title="گزارش مالی" description="فروش، کارمزد و سود" actions={<DateRange from={r[0]} to={r[1]} onChange={(f, t) => setR([f, t])} />} />
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : !q.data ? <LoadingBlock rows={6} /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {[["فروش ناخالص", q.data.gross_sales], ["درآمد تحویل‌شده", q.data.delivered_revenue], ["کارمزد پلتفرم", q.data.commissions], ["بهای تمام‌شده", q.data.cost_of_goods], ["سود", q.data.profit],
              ["بازپرداخت‌ها", q.data.refunds], ["موجودی کیف پول", q.data.balance], ["مطالبات از خریداران", q.data.customer_debts]].map(([l, v]) => (
              <Card key={l as string} className="p-4"><p className="text-xs text-muted-foreground">{l}</p><p className="mt-1 text-lg font-bold tabular-nums">{formatToman(v as number)}</p></Card>))}
          </div>
          <Card><CardHeader><CardTitle>روند فروش</CardTitle></CardHeader><CardContent><TrendChart data={q.data.series} name="فروش" /></CardContent></Card>
          <div className="flex gap-2"><Button variant="outline" onClick={() => import("@/lib/api").then((m) => m.download(`/suppliers/me/accounting-export/?date_from=${r[0]}&date_to=${r[1]}`, "accounting.csv"))}><Banknote /> خروجی حسابداری</Button></div>
        </div>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ RFQ (workshop side) */

export function WorkshopRfqs() {
  return (
    <ListPage<any> title="استعلام قیمت (RFQ)" description="از چند تأمین‌کننده هم‌زمان قیمت بگیرید و مقایسه کنید." endpoint="/rfqs/" rowHref={(r) => `/mechanic/rfqs/${r.id}`}
      headerActions={<Button asChild><Link href="/mechanic/rfqs/new"><Plus /> استعلام جدید</Link></Button>}
      filters={[{ name: "status", label: "وضعیت", options: [{ value: "open", label: "باز" }, { value: "awarded", label: "اعطا شده" }, { value: "closed", label: "بسته" }, { value: "cancelled", label: "لغو شده" }] }]}
      columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "title", header: "عنوان" },
        { key: "quotations_count", header: "پیشنهادها", render: (r: any) => `${formatNumber(r.quotations_count)} از ${formatNumber(r.recipients_count)}` }, dateTime("response_deadline", "مهلت پاسخ", true), status()]} />
  );
}

export function NewRfq({ back }: { back: string }) {
  const [items, setItems] = useState([{ description: "", quantity: "1", part_number: "" }]);
  const [busy, setBusy] = useState(false);
  const fields: FieldDef[] = [
    { name: "title", label: "عنوان استعلام", required: true, full: true },
    { name: "delivery_city", label: "شهر تحویل", required: true }, { name: "delivery_address", label: "نشانی تحویل" },
    { name: "response_deadline", label: "مهلت پاسخ تأمین‌کنندگان", type: "datetime", required: true }, { name: "delivery_deadline", label: "مهلت تحویل", type: "datetime" },
    { name: "vehicle_brand", label: "برند خودرو", type: "select", source: { endpoint: "/vehicles/brands/", label: "name" } },
    { name: "vehicle_model", label: "مدل خودرو", type: "select", source: { endpoint: "/vehicles/models/", label: "name" } }, { name: "vehicle_year", label: "سال ساخت", type: "number" },
    { name: "notes", label: "توضیحات", type: "textarea", full: true },
  ];
  const upd = (i: number, k: string, v: string) => setItems((s) => s.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <>
      <PageHeader title="استعلام جدید" back={back} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>اقلام مورد نیاز</CardTitle></CardHeader><CardContent className="space-y-3">
          {items.map((it, i) => (
            <div key={i} className="grid grid-cols-[1fr_80px_auto] gap-2">
              <Input aria-label="شرح قطعه" placeholder="شرح قطعه *" value={it.description} onChange={(e) => upd(i, "description", e.target.value)} />
              <Input aria-label="تعداد" dir="ltr" inputMode="numeric" value={it.quantity} onChange={(e) => upd(i, "quantity", e.target.value)} />
              <Button variant="ghost" size="icon-sm" aria-label="حذف" disabled={items.length === 1} onClick={() => setItems((s) => s.filter((_, j) => j !== i))}>✕</Button>
              <Input className="col-span-3" aria-label="کد فنی" placeholder="کد فنی / شماره قطعه (اختیاری)" dir="ltr" value={it.part_number} onChange={(e) => upd(i, "part_number", e.target.value)} />
            </div>))}
          <Button variant="outline" size="sm" onClick={() => setItems((s) => [...s, { description: "", quantity: "1", part_number: "" }])}><Plus /> قلم جدید</Button>
        </CardContent></Card>
        <Card><CardHeader><CardTitle>مشخصات</CardTitle></CardHeader><CardContent>
          <FormBuilder fields={fields} submitText={busy ? "..." : "ارسال استعلام"} onSubmit={async (b) => {
            const valid = items.filter((i) => i.description.trim());
            if (!valid.length) { toast.error("حداقل یک قلم وارد کنید."); throw new Error("items"); }
            try {
              setBusy(true);
              const r = await post("/rfqs/", { ...b, vehicle_brand: b.vehicle_brand ? Number(b.vehicle_brand) : null, vehicle_model: b.vehicle_model ? Number(b.vehicle_model) : null,
                items: valid.map((i) => ({ description: i.description, quantity: Number(i.quantity) || 1, part_number: i.part_number })) });
              toast.success("استعلام برای تأمین‌کنندگان ارسال شد.");
              window.location.assign(`${back}/${r.id}`);
            } catch (e: any) {
              toast.error(e.message);
              throw e;
            } finally {
              setBusy(false);
            }
          }} />
        </CardContent></Card>
      </div>
    </>
  );
}

export function RfqDetail({ id, back, ordersBase }: { id: string; back: string; ordersBase: string }) {
  const q = useApi<any>(`/rfqs/${id}/`);
  const qt = useApi<any>(`/rfqs/${id}/quotations/`);
  const [counter, setCounter] = useState<Record<number, string>>({});
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const r = q.data;
  const done = () => { q.refetch(); qt.refetch(); };
  return (
    <>
      <PageHeader title={`${r.title}`} back={back} description={`${r.number} · مهلت پاسخ: ${jDateTime(r.response_deadline)}`} actions={<>
        <StatusBadge status={r.status} label={r.status_display} />
        {r.status === "open" && <ActionButton label="لغو استعلام" confirm="استعلام لغو شود؟" path={`/rfqs/${r.id}/cancel/`} onDone={done} />}</>} />
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>اقلام درخواستی</CardTitle></CardHeader>
            <DataTable rows={r.items} columns={[{ key: "description", header: "شرح", render: (i: any) => i.product_name || i.description }, { key: "part_number", header: "کد فنی", render: (i: any) => i.part_number || "—" }, { key: "quantity", header: "تعداد", render: (i: any) => formatNumber(i.quantity) }]} /></Card>
          <Card><CardHeader><CardTitle>پیشنهادهای دریافتی</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              {qt.isLoading ? <LoadingBlock rows={2} /> : !(qt.data?.quotations?.length) ? <EmptyState title="هنوز پیشنهادی نرسیده است" /> : qt.data.quotations.map((x: any) => (
                <div key={x.id} className="rounded-xl border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-bold">{x.supplier_name} <span className="text-xs font-normal text-muted-foreground">{x.supplier_city}</span></p><StatusBadge status={x.status} label={x.status_display} /></div>
                  <div className="mt-2 grid gap-1 text-sm sm:grid-cols-3"><span>جمع اقلام: <Money value={x.items_total} /></span><span>حمل: <Money value={x.delivery_cost} /></span><span>مجموع: <Money value={x.total} strong /></span>
                    <span>زمان تحویل: {formatNumber(x.delivery_days)} روز</span><span>اعتبار: {jDate(x.valid_until)}</span>{x.counter_total ? <span>پیشنهاد شما: <Money value={x.counter_total} /></span> : null}</div>
                  {x.notes && <p className="mt-1 text-xs text-muted-foreground">{x.notes}</p>}
                  {["submitted", "countered", "revised"].includes(x.status) && r.status === "open" && (
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <ActionButton label="پذیرش و ثبت سفارش" variant="success" confirm="این پیشنهاد پذیرفته شود؟" path={`/rfqs/${r.id}/quotations/${x.id}/accept/`} onDone={done} success="سفارش ایجاد شد." />
                      <ActionButton label="رد" confirm="رد پیشنهاد؟" path={`/rfqs/${r.id}/quotations/${x.id}/reject/`} onDone={done} />
                      <Input aria-label="پیشنهاد متقابل" placeholder="پیشنهاد قیمت (تومان)" dir="ltr" className="h-9 w-44" value={counter[x.id] ?? ""} onChange={(e) => setCounter((s) => ({ ...s, [x.id]: e.target.value }))} />
                      <Button size="sm" variant="outline" disabled={!counter[x.id]} onClick={() => post(`/rfqs/${r.id}/quotations/${x.id}/counter/`, { proposed_total: Number(counter[x.id]) }).then(() => { toast.success("پیشنهاد متقابل ارسال شد."); done(); }).catch((e) => toast.error(e.message))}>پیشنهاد متقابل</Button>
                    </div>)}
                  {x.order && <p className="mt-2 text-sm">سفارش: <Link className="text-primary" href={`${ordersBase}/${x.order}`}>{x.order_number}</Link></p>}
                </div>))}
            </CardContent></Card>
        </div>
        <Card><CardHeader><CardTitle>اطلاعات</CardTitle></CardHeader><CardContent><KeyValue cols={1} items={[["شهر تحویل", r.delivery_city || "—"], ["نشانی", r.delivery_address || "—"], ["خودرو", `${r.vehicle_brand_name} ${r.vehicle_model_name}`.trim() || "—"], ["توضیحات", r.notes || "—"], ["گیرندگان", formatNumber(r.recipients_count)]]} /></CardContent></Card>
      </div>
    </>
  );
}

export { BadgePercent, FormDialogButton, Textarea, api, patch };
