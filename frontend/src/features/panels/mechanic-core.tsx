"use client";

import {
  AlertTriangle, CalendarClock, CheckCircle2, ClipboardList, Hammer, Inbox, PackageCheck, Plus, Printer, Receipt, Star, Truck, Users, Wallet, Wrench, XCircle,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { BarList, TrendChart } from "@/components/charts/charts";
import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { Money } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { OrderTimeline } from "@/features/finance/buyer";
import { RepairStepper, RepairTotals } from "@/features/workshops/repair-common";
import { VehiclePartsList } from "@/features/workshops/vehicle-parts";
import { useApi } from "@/hooks/use-api";
import { patch, post } from "@/lib/api";
import { formatKm, formatNumber, formatToman, isoDate, jDate, jDateLong, jDateTime, jTime } from "@/lib/format";

import { ActionButton, FormDialogButton, LinkButton, ListPage, StatsGrid, bool, dateTime, money, status } from "./kit";

/* ------------------------------------------------------------------ dashboard */

export function MechanicDashboard() {
  return (
    <>
      <PageHeader title="داشبورد تعمیرگاه" description="خلاصه نوبت‌ها، تعمیرات و وضعیت مالی امروز" actions={<LinkButton href="/mechanic/reception" size="default"><Plus /> پذیرش خودرو</LinkButton>} />
      <StatsGrid endpoint="/workshops/me/dashboard/" stats={[
        { label: "نوبت‌های امروز", value: (d) => formatNumber(d.today_appointments.length), icon: CalendarClock, href: "/mechanic/calendar" },
        { label: "درخواست‌های جدید", value: (d) => formatNumber(d.pending_requests), icon: Inbox, tone: "warning", href: "/mechanic/booking-requests" },
        { label: "در حال تعمیر", value: (d) => formatNumber(d.in_repair), icon: Wrench, tone: "accent", href: "/mechanic/repairs" },
        { label: "آماده تحویل", value: (d) => formatNumber(d.ready_for_delivery), icon: CheckCircle2, tone: "success", href: "/mechanic/repairs?status=ready" },
        { label: "درآمد امروز", value: (d) => formatToman(d.revenue_today), icon: Wallet, tone: "success" },
        { label: "درآمد این ماه", value: (d) => formatToman(d.revenue_month), icon: Wallet, hint: (d) => `هزینه‌ها: ${formatToman(d.expenses_month)}` },
        { label: "مطالبات باز", value: (d) => formatToman(d.receivables), icon: Receipt, tone: "warning", href: "/mechanic/invoices" },
        { label: "سفارش‌های قطعه باز", value: (d) => formatNumber(d.parts_orders_open), icon: PackageCheck, tone: "accent", href: "/mechanic/orders", hint: (d) => `در راه: ${formatNumber(d.pending_deliveries)}` },
      ]}>
        {(d) => (
          <div className="grid gap-6 xl:grid-cols-3">
            <div className="space-y-6 xl:col-span-2">
              <Card><CardHeader><CardTitle>درآمد ۳۰ روز اخیر</CardTitle></CardHeader><CardContent><TrendChart data={d.revenue_series} name="درآمد" /></CardContent></Card>
              <Card><CardHeader><CardTitle>عملکرد کارکنان</CardTitle></CardHeader><CardContent>
                <BarList data={d.staff_performance.map((s: any) => ({ label: s.name || "—", value: s.revenue }))} />
              </CardContent></Card>
            </div>
            <div className="space-y-6">
              <Card><CardHeader><CardTitle>نوبت‌های امروز</CardTitle><Link href="/mechanic/calendar" className="text-xs text-primary">تقویم</Link></CardHeader>
                <ul className="divide-y">{d.today_appointments.length === 0 ? <li><EmptyState title="امروز نوبتی ندارید" /></li> : d.today_appointments.map((a: any) => (
                  <li key={a.id}><Link href={`/mechanic/appointments/${a.id}`} className="block p-4 text-sm hover:bg-muted/40">
                    <div className="flex justify-between"><span className="font-semibold">{a.customer__first_name} {a.customer__last_name}</span><StatusBadge status={a.status} label={STATUS_FA[a.status] ?? a.status} /></div>
                    <p className="text-xs text-muted-foreground">{jTime(a.starts_at)} · {a.vehicle__brand__name} {a.vehicle__model__name} {a.workshop_service__service__name ? `· ${a.workshop_service__service__name}` : ""}</p>
                  </Link></li>))}</ul></Card>
              <Card><CardHeader><CardTitle>امتیاز و مشتریان</CardTitle></CardHeader><CardContent>
                <KeyValue cols={1} items={[["امتیاز", <span key="r" className="inline-flex items-center gap-1"><Star className="h-4 w-4 fill-amber-400 text-amber-400" />{formatNumber(d.rating)} ({formatNumber(d.rating_count)} نظر)</span>],
                  ["مشتریان", formatNumber(d.customer_count)], ["تکمیل‌شده این ماه", formatNumber(d.completed_this_month)]]} />
              </CardContent></Card>
            </div>
          </div>
        )}
      </StatsGrid>
    </>
  );
}

const STATUS_FA: Record<string, string> = { pending: "در انتظار", confirmed: "تأیید شده", checked_in: "پذیرش شده", completed: "انجام شده", cancelled: "لغو شده", rejected: "رد شده", no_show: "عدم حضور" };

/* ------------------------------------------------------------------ calendar */

function weekStart(d: Date) {
  const x = new Date(d);
  const shift = (x.getDay() + 1) % 7; // Saturday-first week
  x.setDate(x.getDate() - shift);
  x.setHours(0, 0, 0, 0);
  return x;
}

export function MechanicCalendar() {
  const [anchor, setAnchor] = useState(() => weekStart(new Date()));
  const [branch, setBranch] = useState("");
  const end = new Date(anchor);
  end.setDate(end.getDate() + 6);
  const branches = useApi<any>("/workshops/me/branches/");
  const q = useApi<any[]>("/appointments/workshop/calendar/", { start: isoDate(anchor), end: isoDate(end), ...(branch ? { branch } : {}) });
  const days = useMemo(() => Array.from({ length: 7 }, (_, i) => { const d = new Date(anchor); d.setDate(d.getDate() + i); return d; }), [anchor]);
  const shift = (n: number) => setAnchor((a) => { const x = new Date(a); x.setDate(x.getDate() + n); return x; });
  const events = q.data ?? [];
  const brs = Array.isArray(branches.data) ? branches.data : branches.data?.results ?? [];
  return (
    <>
      <PageHeader title="تقویم نوبت‌ها" description={`${jDateLong(anchor)} تا ${jDateLong(end)}`} actions={<>
        {brs.length > 1 && (
          <NativeSelect aria-label="شعبه" value={branch} onChange={(e) => setBranch(e.target.value)} className="w-40">
            <option value="">همه شعبه‌ها</option>{brs.map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </NativeSelect>)}
        <Button variant="outline" onClick={() => shift(-7)}>هفته قبل</Button>
        <Button variant="outline" onClick={() => setAnchor(weekStart(new Date()))}>این هفته</Button>
        <Button variant="outline" onClick={() => shift(7)}>هفته بعد</Button>
        <WalkInAppointment onDone={() => q.refetch()} />
      </>} />
      {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4 2xl:grid-cols-7">
          {days.map((d) => {
            const key = isoDate(d);
            const list = events.filter((e) => isoDate(new Date(e.starts_at)) === key);
            const today = key === isoDate();
            return (
              <Card key={key} className={today ? "border-primary" : ""}>
                <CardHeader className="py-3"><CardTitle className="text-sm">{jDateLong(d)}</CardTitle>{today && <Badge tone="primary">امروز</Badge>}</CardHeader>
                <ul className="min-h-16 divide-y">
                  {q.isLoading ? <li className="p-3"><LoadingBlock rows={1} /></li> : list.length === 0 ? <li className="p-3 text-xs text-muted-foreground">نوبتی نیست</li> : list.map((e) => (
                    <li key={e.id}><Link href={`/mechanic/appointments/${e.id}`} className="block p-3 text-xs hover:bg-muted/40">
                      <div className="flex items-center justify-between"><b className="tabular-nums">{jTime(e.starts_at)}</b><StatusBadge status={e.status} label={e.status_display} /></div>
                      <p className="mt-1 font-semibold">{e.customer}</p><p className="text-muted-foreground">{e.vehicle}{e.service ? ` · ${e.service}` : ""}</p>
                    </Link></li>))}
                </ul>
              </Card>
            );
          })}
        </div>
      )}
    </>
  );
}

function WalkInAppointment({ onDone }: { onDone: () => void }) {
  const customers = useApi<any[]>("/workshops/me/customers/");
  const pairs = useMemo(() => (customers.data ?? []).flatMap((c: any) => c.vehicles.map((v: any) => ({ customer: c.id, vehicle: v.id, label: `${c.full_name} — ${v.name} (${v.plate || "بدون پلاک"})` }))), [customers.data]);
  const fields: FieldDef[] = useMemo(() => [
    { name: "vehicle", label: "مشتری و خودرو", type: "select", required: true, full: true, options: pairs.map((p) => ({ value: p.vehicle, label: p.label })) },
    { name: "branch", label: "شعبه", type: "select", required: true, source: { endpoint: "/workshops/me/branches/", label: "name" } },
    { name: "workshop_service", label: "خدمت", type: "select", source: { endpoint: "/workshops/me/services/", label: "display_title" } },
    { name: "starts_at", label: "زمان نوبت", type: "datetime", required: true },
    { name: "source", label: "منبع", type: "select", options: [{ value: "walk_in", label: "حضوری" }, { value: "phone", label: "تلفنی" }], defaultValue: "walk_in" },
    { name: "customer_notes", label: "توضیحات", type: "textarea" },
  ], [pairs]);
  return (
    <FormDialogButton label="ثبت نوبت حضوری/تلفنی" title="ثبت نوبت دستی" variant="default" icon={<Plus />} path="/appointments/workshop/walk-in/" fields={fields} onDone={onDone}
      transform={(b) => ({ ...b, customer: pairs.find((p) => p.vehicle === Number(b.vehicle))?.customer, vehicle: Number(b.vehicle), branch: Number(b.branch), workshop_service: b.workshop_service ? Number(b.workshop_service) : null })}
      success="نوبت ثبت شد." />
  );
}


/** Vehicle specs + factory/registered parts as shared by the owner (needs an active access grant, which booking creates). */
export function VehicleSummaryCard({ vehicleId }: { vehicleId: number | string }) {
  const q = useApi<any>(`/workshops/me/vehicles/${vehicleId}/`);
  const [all, setAll] = useState(false);
  if (q.isLoading) return <Card><CardContent><LoadingBlock rows={2} /></CardContent></Card>;
  if (q.error) return <Card><CardHeader><CardTitle>مشخصات خودرو</CardTitle></CardHeader><CardContent><p className="text-sm text-muted-foreground">دسترسی به اطلاعات این خودرو برای تعمیرگاه فعال نیست.</p></CardContent></Card>;
  const v = q.data.vehicle;
  const parts: any[] = q.data.parts ?? [];
  const shown = all ? parts : parts.slice(0, 8);
  return (
    <Card>
      <CardHeader><CardTitle>مشخصات و قطعات خودرو</CardTitle><LinkButton href={`/mechanic/customers/vehicles/${vehicleId}`}>مشاهده کامل</LinkButton></CardHeader>
      <CardContent className="space-y-4">
        <KeyValue cols={1} items={[["خودرو", `${v.brand_name} ${v.model_name} ${v.trim_name ?? ""}`.trim()], ["سال", v.year], ["موتور", v.engine_name || "—"], ["سوخت / گیربکس", `${v.fuel_type_display} / ${v.transmission_display}`],
          ["کارکرد", formatKm(v.current_mileage)], ["شماره شاسی", <span key="v" className="ltr">{v.vin_masked || "—"}</span>]]} />
        <div>
          <p className="mb-1.5 text-xs font-semibold text-muted-foreground">قطعات ثبت‌شده ({formatNumber(parts.length)})</p>
          {parts.length === 0 ? <p className="text-xs text-muted-foreground">مالک هنوز فهرست قطعات را ثبت نکرده است.</p> : (
            <ul className="space-y-1">{shown.map((p) => <li key={p.id} className="flex justify-between gap-2 text-xs"><span>{p.name}{p.brand_name && <span className="text-muted-foreground"> · {p.brand_name}</span>}</span><span className="shrink-0 text-muted-foreground">{p.category_display}</span></li>)}</ul>
          )}
          {parts.length > 8 && <button type="button" className="mt-1 cursor-pointer text-xs text-primary" onClick={() => setAll((x) => !x)}>{all ? "کمتر" : `نمایش همه (${formatNumber(parts.length)})`}</button>}
        </div>
      </CardContent>
    </Card>
  );
}

/* ------------------------------------------------------------------ appointments */

const APPT_FILTERS = [{ name: "status", label: "وضعیت", options: Object.entries(STATUS_FA).map(([value, label]) => ({ value, label })) }];

function apptColumns() {
  return [
    { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> },
    { key: "customer", header: "مشتری", render: (r: any) => r.customer?.full_name ?? "—" },
    { key: "vehicle_name", header: "خودرو" }, { key: "service_name", header: "خدمت", hideOnMobile: true },
    dateTime("starts_at", "زمان"), status(),
  ];
}

export function BookingRequests() {
  return (
    <ListPage<any> title="درخواست‌های نوبت" description="درخواست‌های در انتظار تأیید شما" endpoint="/appointments/workshop/" params={{ status: "pending" }} searchable={false}
      rowHref={(r) => `/mechanic/appointments/${r.id}`} columns={apptColumns()}
      rowActions={(r, refresh) => <>
        <ActionButton label="تأیید" variant="success" path={`/appointments/workshop/${r.id}/confirm/`} onDone={refresh} success="نوبت تأیید شد." />
        <ActionButton label="رد" variant="outline" reason="required" confirm="رد درخواست نوبت" path={`/appointments/workshop/${r.id}/reject/`} body={(reason: string) => ({ reason })} onDone={refresh} success="درخواست رد شد." />
      </>} />
  );
}

export function MechanicAppointments() {
  return <ListPage<any> title="نوبت‌ها" endpoint="/appointments/workshop/" filters={APPT_FILTERS} searchPlaceholder="شماره، نام یا موبایل مشتری..." rowHref={(r) => `/mechanic/appointments/${r.id}`} columns={apptColumns()} />;
}

export function MechanicAppointmentDetail({ id }: { id: string }) {
  const q = useApi<any>(`/appointments/workshop/${id}/`);
  const router = useRouter();
  const [newTime, setNewTime] = useState("");
  const [notes, setNotes] = useState<string | null>(null);
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const a = q.data;
  const base = `/appointments/workshop/${a.id}`;
  const done = () => q.refetch();
  return (
    <>
      <PageHeader title={`نوبت ${a.number}`} back="/mechanic/appointments" actions={<StatusBadge status={a.status} label={a.status_display} />} />
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardContent><KeyValue items={[["مشتری", `${a.customer?.full_name ?? ""} ${a.customer?.phone ?? ""}`], ["خودرو", `${a.vehicle_name} ${a.vehicle_plate ? `(${a.vehicle_plate})` : ""}`], ["شعبه", a.branch_name],
            ["خدمت", a.service_name], ["زمان", `${jDateLong(a.starts_at)} — ${jTime(a.starts_at)} تا ${jTime(a.ends_at)}`], ["منبع", a.source_display], ["برآورد", a.estimated_price ? formatToman(a.estimated_price) : "—"],
            ["نوع", a.at_home ? `در محل: ${a.service_address}` : "مراجعه حضوری"], ["توضیحات مشتری", a.customer_notes || "—"],
            ...(a.rejection_reason ? [["دلیل رد", a.rejection_reason] as [string, string]] : []), ...(a.cancel_reason ? [["دلیل لغو", a.cancel_reason] as [string, string]] : [])]} /></CardContent></Card>
          <Card><CardHeader><CardTitle>یادداشت داخلی</CardTitle></CardHeader><CardContent className="space-y-2">
            <textarea className="min-h-20 w-full rounded-lg border bg-card p-3 text-sm" aria-label="یادداشت داخلی" value={notes ?? a.internal_notes ?? ""} onChange={(e) => setNotes(e.target.value)} />
            <Button size="sm" variant="outline" disabled={notes === null} onClick={() => patch(`${base}/`, { internal_notes: notes }).then(() => { toast.success("ذخیره شد."); done(); }).catch((e) => toast.error(e.message))}>ذخیره یادداشت</Button>
          </CardContent></Card>
        </div>
        <div className="space-y-6">
          <VehicleSummaryCard vehicleId={a.vehicle} />
          <Card><CardHeader><CardTitle>عملیات</CardTitle></CardHeader><CardContent className="flex flex-wrap gap-2">
            {a.status === "pending" && <>
              <ActionButton label="تأیید نوبت" variant="success" path={`${base}/confirm/`} onDone={done} />
              <ActionButton label="رد" reason="required" confirm="رد نوبت" path={`${base}/reject/`} body={(reason: string) => ({ reason })} onDone={done} />
            </>}
            {a.status === "confirmed" && <>
              <ActionButton label="پذیرش خودرو" variant="default" icon={<Hammer />} path={`${base}/check-in/`} onDone={() => undefined} success="خودرو پذیرش شد."
                body={{}} />
              <ActionButton label="عدم حضور" confirm="ثبت عدم حضور؟" path={`${base}/no-show/`} onDone={done} />
            </>}
            {a.status === "checked_in" && <ActionButton label="تکمیل نوبت" variant="success" path={`${base}/complete/`} onDone={done} />}
            {["pending", "confirmed"].includes(a.status) && <ActionButton label="لغو نوبت" reason="required" confirm="لغو نوبت" path={`${base}/cancel/`} body={(reason: string) => ({ reason })} onDone={done} />}
            {a.repair_order_id && <LinkButton href={`/mechanic/repairs/${a.repair_order_id}`}><Wrench /> سفارش تعمیر</LinkButton>}
          </CardContent></Card>
          {["pending", "confirmed"].includes(a.status) && (
            <Card><CardHeader><CardTitle>تغییر زمان</CardTitle></CardHeader><CardContent className="space-y-2">
              <JalaliDateTimeInput aria-label="زمان جدید" value={newTime} onChange={setNewTime} />
              <Button size="sm" disabled={!newTime} onClick={() => post(`${base}/reschedule/`, { starts_at: new Date(newTime).toISOString() }).then(() => { toast.success("زمان تغییر کرد."); done(); }).catch((e) => toast.error(e.message))}>ثبت زمان جدید</Button>
            </CardContent></Card>
          )}
          <Card><CardHeader><CardTitle>روند نوبت</CardTitle></CardHeader><CardContent><OrderTimeline history={(a.history ?? []).map((h: any) => ({ ...h, note: h.note || h.to_status }))} /></CardContent></Card>
        </div>
      </div>
      <span className="hidden">{router ? "" : ""}</span>
    </>
  );
}

/* ------------------------------------------------------------------ reception */

export function Reception() {
  const router = useRouter();
  const customers = useApi<any[]>("/workshops/me/customers/");
  const [customerId, setCustomerId] = useState("");
  const list = customers.data ?? [];
  const vehicles: any[] = list.find((c) => String(c.id) === customerId)?.vehicles ?? [];
  const [vehicleId, setVehicleId] = useState("");
  const fields: FieldDef[] = [
    { name: "mileage_in", label: "کارکرد هنگام ورود (کیلومتر)", type: "number", required: true },
    { name: "fuel_level", label: "سطح سوخت (٪)", type: "number", min: 0, max: 100 },
    { name: "branch", label: "شعبه", type: "select", source: { endpoint: "/workshops/me/branches/", label: "name" } },
    { name: "assigned_mechanic", label: "مکانیک مسئول", type: "select", source: { endpoint: "/workshops/me/staff/", label: (r: any) => `${r.first_name} ${r.last_name}`.trim() || r.phone, params: { role: "mechanic" } } },
    { name: "promised_at", label: "زمان تحویل وعده‌داده‌شده", type: "datetime" },
    { name: "reported_issue", label: "مشکل اعلامی مشتری", type: "textarea", full: true },
    { name: "visible_damage", label: "آسیب‌های ظاهری", type: "textarea", full: true },
  ];
  return (
    <>
      <PageHeader title="پذیرش خودرو" description="مشتری و خودرو را انتخاب کنید یا مشتری حضوری جدید ثبت کنید." actions={<WalkInCustomer onDone={(c) => { customers.refetch(); setCustomerId(String(c.customer.id)); if (c.vehicle_id) setVehicleId(String(c.vehicle_id)); }} />} />
      <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
        <Card><CardHeader><CardTitle>۱. مشتری و خودرو</CardTitle></CardHeader><CardContent className="space-y-3">
          <div><Label htmlFor="rc-customer">مشتری</Label>
            <NativeSelect id="rc-customer" value={customerId} onChange={(e) => { setCustomerId(e.target.value); setVehicleId(""); }}>
              <option value="">انتخاب کنید</option>{list.map((c) => <option key={c.id} value={c.id}>{c.full_name} — {c.phone}</option>)}
            </NativeSelect></div>
          <div><Label htmlFor="rc-vehicle">خودرو</Label>
            <NativeSelect id="rc-vehicle" value={vehicleId} disabled={!customerId} onChange={(e) => setVehicleId(e.target.value)}>
              <option value="">انتخاب کنید</option>{vehicles.map((v) => <option key={v.id} value={v.id}>{v.name} {v.plate ? `(${v.plate})` : ""}</option>)}
            </NativeSelect></div>
          {customers.isLoading && <LoadingBlock rows={1} />}
        </CardContent></Card>
        <Card><CardHeader><CardTitle>۲. اطلاعات پذیرش</CardTitle></CardHeader><CardContent>
          {!vehicleId ? <EmptyState title="ابتدا خودرو را انتخاب کنید" icon={Wrench} /> : (
            <FormBuilder fields={fields} submitText="ثبت پذیرش و ایجاد سفارش تعمیر"
              onSubmit={async (b) => {
                try {
                  const o = await post("/repairs/workshop/", { ...b, vehicle: Number(vehicleId), branch: b.branch ? Number(b.branch) : null, assigned_mechanic: b.assigned_mechanic ? Number(b.assigned_mechanic) : null, mileage_in: b.mileage_in ?? 0 });
                  toast.success("پذیرش ثبت شد.");
                  router.push(`/mechanic/repairs/${o.id}`);
                } catch (e: any) {
                  toast.error(e.message);
                  throw e;
                }
              }} />
          )}
        </CardContent></Card>
      </div>
    </>
  );
}

function WalkInCustomer({ onDone }: { onDone: (r: any) => void }) {
  const fields: FieldDef[] = [
    { name: "phone", label: "شماره موبایل", type: "phone", required: true },
    { name: "first_name", label: "نام", required: true }, { name: "last_name", label: "نام خانوادگی" },
    { name: "brand", label: "برند خودرو", type: "select", source: { endpoint: "/vehicles/brands/", label: "name" } },
    { name: "model", label: "مدل خودرو", type: "select", source: { endpoint: "/vehicles/models/", label: (r: any) => `${r.brand_name ?? ""} ${r.name}`.trim() } },
    { name: "year", label: "سال ساخت", type: "number" }, { name: "plate", label: "پلاک" }, { name: "mileage", label: "کارکرد", type: "number" },
  ];
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}><Users /> ثبت مشتری حضوری</Button>
      {open && (
        <WalkInDialog fields={fields} onClose={() => setOpen(false)} onDone={(r) => { setOpen(false); onDone(r); }} />
      )}
    </>
  );
}

import { Dialog, DialogContent } from "@/components/ui/dialog";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

function WalkInDialog({ fields, onClose, onDone }: { fields: FieldDef[]; onClose: () => void; onDone: (r: any) => void }) {
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title="ثبت مشتری و خودرو حضوری" description="در صورت نبود حساب، یک حساب برای مشتری ساخته می‌شود که بعداً با کد پیامکی فعال می‌کند." size="lg">
        <FormBuilder fields={fields} onCancel={onClose} onSubmit={async (b) => {
          try {
            const r = await post("/workshops/me/customers/walk-in/", b);
            toast.success("مشتری ثبت شد.");
            onDone(r);
          } catch (e: any) {
            toast.error(e.message);
            throw e;
          }
        }} />
      </DialogContent>
    </Dialog>
  );
}

/* ------------------------------------------------------------------ repairs */

const REPAIR_STATUS_FA: Record<string, string> = {
  draft: "پیش‌نویس", received: "پذیرش شده", inspection: "در بازدید", awaiting_approval: "در انتظار تأیید", awaiting_parts: "در انتظار قطعه", parts_ordered: "قطعه سفارش شد",
  parts_received: "قطعه رسید", in_progress: "در حال تعمیر", quality_check: "کنترل کیفیت", ready: "آماده تحویل", delivered: "تحویل شده", cancelled: "لغو شده",
};
const REPAIR_FILTERS = [{ name: "status", label: "وضعیت", options: Object.entries(REPAIR_STATUS_FA).map(([value, label]) => ({ value, label })) }];

export function MechanicRepairs({ params, title = "سفارش‌های تعمیر", description }: { params?: Record<string, any>; title?: string; description?: string }) {
  return (
    <ListPage<any> title={title} description={description} endpoint="/repairs/workshop/" params={params} filters={REPAIR_FILTERS} searchPlaceholder="شماره، مشتری یا پلاک..." rowHref={(r) => `/mechanic/repairs/${r.id}`}
      headerActions={<LinkButton href="/mechanic/reception" variant="default" size="default"><Plus /> پذیرش جدید</LinkButton>}
      columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "customer_name", header: "مشتری" }, { key: "vehicle_name", header: "خودرو", render: (r: any) => `${r.vehicle_name} ${r.vehicle_plate ?? ""}` },
        { key: "mechanic_name", header: "مکانیک", hideOnMobile: true, render: (r: any) => r.mechanic_name || "—" }, money("total", "مبلغ"),
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        { key: "promised_at", header: "تحویل", hideOnMobile: true, render: (r: any) => jDate(r.promised_at) }]} />
  );
}

export function Estimates() {
  const q = useApi<any>("/repairs/workshop/", { page_size: 100 });
  const rows: any[] = (q.data?.results ?? []).filter((r: any) => ["received", "inspection", "awaiting_approval"].includes(r.status) || r.approval_status === "pending");
  return (
    <>
      <PageHeader title="برآوردها و بازدیدها" description="سفارش‌هایی که نیاز به بازدید فنی یا تأیید برآورد هزینه دارند" />
      <Card>
        {q.error ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : (
          <DataTable loading={q.isLoading} rows={rows} rowHref={(r: any) => `/mechanic/repairs/${r.id}`} empty={<EmptyState icon={ClipboardList} title="موردی در انتظار نیست" />}
            columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "customer_name", header: "مشتری" }, { key: "vehicle_name", header: "خودرو" }, money("total", "برآورد"),
              { key: "status", header: "مرحله", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
              { key: "approval_status", header: "تأیید مشتری", render: (r: any) => <StatusBadge status={r.approval_status === "approved" ? "approved" : r.approval_status === "rejected" ? "rejected" : "pending"} label={({ approved: "تأیید شده", rejected: "رد شده", pending: "در انتظار", none: "ارسال نشده" } as any)[r.approval_status] ?? r.approval_status} /> }]} />
        )}
      </Card>
    </>
  );
}

const ITEM_FIELDS: FieldDef[] = [
  { name: "item_type", label: "نوع", type: "select", required: true, options: [{ value: "labor", label: "دستمزد" }, { value: "part", label: "قطعه" }, { value: "other", label: "سایر هزینه‌ها" }] },
  { name: "description", label: "شرح", required: true },
  { name: "quantity", label: "تعداد", type: "number", defaultValue: 1, required: true }, { name: "unit_price", label: "مبلغ واحد", type: "money", required: true },
  { name: "discount", label: "تخفیف", type: "money", defaultValue: 0 },
  { name: "workshop_service", label: "خدمت کاتالوگ", type: "select", source: { endpoint: "/workshops/me/services/", label: "display_title" }, hidden: (v) => v.item_type !== "labor" },
  { name: "stock_item", label: "کالای انبار تعمیرگاه", type: "select", source: { endpoint: "/inventory/workshop/", label: (r: any) => `${r.name} (${formatNumber(r.quantity)})` }, hidden: (v) => v.item_type !== "part" },
  { name: "part_brand", label: "برند قطعه", hidden: (v) => v.item_type !== "part" }, { name: "part_number", label: "کد فنی", hidden: (v) => v.item_type !== "part" },
  { name: "warranty_days", label: "گارانتی (روز)", type: "number", defaultValue: 0 },
];

export function MechanicRepairDetail({ id }: { id: string }) {
  const q = useApi<any>(`/repairs/workshop/${id}/`);
  const inv = useApi<any>(q.data?.final_invoice ? `/finance/invoices/workshop/${q.data.final_invoice}/` : null);
  const [edit, setEdit] = useState(false);
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const o = q.data;
  const base = `/repairs/workshop/${o.id}`;
  const done = () => { q.refetch(); inv.refetch(); };
  const editable = !["delivered", "cancelled"].includes(o.status);
  const infoFields: FieldDef[] = [
    { name: "assigned_mechanic", label: "مکانیک مسئول", type: "select", source: { endpoint: "/workshops/me/staff/", label: (r: any) => `${r.first_name} ${r.last_name}`.trim() || r.phone } },
    { name: "promised_at", label: "زمان تحویل", type: "datetime" }, { name: "warranty_days", label: "گارانتی خدمات (روز)", type: "number" },
    { name: "reported_issue", label: "مشکل اعلامی", type: "textarea" }, { name: "visible_damage", label: "آسیب‌های ظاهری", type: "textarea" },
    { name: "customer_notes", label: "یادداشت برای مشتری", type: "textarea" }, { name: "internal_notes", label: "یادداشت داخلی", type: "textarea" },
    { name: "warranty_terms", label: "شرایط گارانتی", type: "textarea", full: true },
  ];
  return (
    <>
      <PageHeader title={`سفارش تعمیر ${o.number}`} back="/mechanic/repairs" description={`${o.customer?.full_name ?? ""} · ${o.vehicle_name} ${o.vehicle_plate ?? ""}`}
        actions={<><StatusBadge status={o.status} label={o.status_display} /><Button variant="outline" size="sm" onClick={() => window.print()}><Printer /> چاپ</Button></>} />
      <Card className="mb-6 p-4"><RepairStepper status={o.status} /></Card>

      {editable && o.approval_status === "pending" && <Card className="mb-6 border-warning/40 bg-warning-soft/60"><CardContent className="flex items-center gap-2 text-sm font-semibold text-warning"><AlertTriangle className="h-5 w-5" /> برآورد در انتظار تأیید مشتری است ({formatToman(o.total)}).</CardContent></Card>}
      {editable && o.requires_reapproval && <Card className="mb-6 border-warning/40 bg-warning-soft/60"><CardContent className="flex items-center gap-2 text-sm font-semibold text-warning"><AlertTriangle className="h-5 w-5" /> اقلام پس از تأیید تغییر کرده‌اند؛ برآورد جدید باید ارسال و تأیید شود.</CardContent></Card>}

      <Card className="mb-6"><CardHeader><CardTitle>تغییر مرحله</CardTitle></CardHeader><CardContent className="flex flex-wrap gap-2">
        {o.allowed_transitions?.length ? o.allowed_transitions.map((t: string) => t === "cancelled"
          ? <ActionButton key={t} label="لغو سفارش" variant="outline" reason="required" confirm="لغو سفارش تعمیر" path={`${base}/transition/`} body={(note: string) => ({ status: t, note })} onDone={done} />
          : <ActionButton key={t} label={REPAIR_STATUS_FA[t] ?? t} variant="outline" path={`${base}/transition/`} body={{ status: t }} onDone={done} success="مرحله به‌روز شد." />)
          : <p className="text-sm text-muted-foreground">مرحله بعدی مجاز نیست.</p>}
        {editable && <ActionButton label="ارسال برآورد به مشتری" variant="default" icon={<CheckCircle2 />} path={`${base}/estimate/`} body={{}} onDone={done} success="برآورد برای مشتری ارسال شد." />}
        {editable && <ActionButton label="درخواست قطعه (RFQ)" variant="outline" icon={<Truck />} path={`${base}/purchase-request/`} body={{}} onDone={done} success="درخواست خرید قطعه ایجاد شد." />}
      </CardContent></Card>

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>اقلام و هزینه‌ها</CardTitle>{editable && <FormDialogButton label="افزودن قلم" title="افزودن قلم به سفارش" icon={<Plus />} fields={ITEM_FIELDS} path={`${base}/items/`} onDone={done}
            transform={(b) => ({ ...b, quantity: b.quantity || 1, discount: b.discount || 0, warranty_days: b.warranty_days || 0, workshop_service: b.workshop_service ? Number(b.workshop_service) : null, stock_item: b.stock_item ? Number(b.stock_item) : null })} />}</CardHeader>
            <DataTable rows={o.items} empty={<EmptyState title="هنوز قلمی ثبت نشده" />}
              actions={editable ? (r: any) => <ActionButton label="حذف" confirm="حذف قلم؟" method="DELETE" path={`${base}/items/${r.id}/`} onDone={done} variant="ghost" /> : undefined}
              columns={[{ key: "item_type_display", header: "نوع" }, { key: "description", header: "شرح", render: (r: any) => <>{r.description}{r.stock_item_name && <span className="text-xs text-muted-foreground"> · انبار: {r.stock_item_name}</span>}{r.added_after_approval && <Badge tone="warning" className="mr-1">پس از تأیید</Badge>}</> },
                { key: "quantity", header: "تعداد", render: (r: any) => formatNumber(Number(r.quantity)) }, money("unit_price", "مبلغ واحد"), money("total", "جمع")]} />
            <div className="border-t p-4"><RepairTotals o={o} /></div></Card>

          <Card><CardHeader><CardTitle>بازدید فنی</CardTitle>{editable && <ActionButton label="شروع بازدید جدید" path={`${base}/inspection/`} body={{}} onDone={done} success="چک‌لیست بازدید ایجاد شد." />}</CardHeader>
            <CardContent className="space-y-6">
              {o.inspections?.length ? o.inspections.map((ins: any) => <InspectionEditor key={ins.id} ins={ins} base={base} onChange={done} />) : <EmptyState title="بازدیدی ثبت نشده" description="برای ثبت چک‌لیست بازدید، یک بازدید جدید شروع کنید." />}
            </CardContent></Card>

          <Card><CardHeader><CardTitle>تصاویر</CardTitle>{editable && <FormDialogButton label="افزودن تصویر" title="افزودن تصویر" icon={<Plus />} path={`${base}/photos/`} onDone={done}
            fields={[{ name: "image", label: "تصویر", type: "image", required: true }, { name: "stage", label: "مرحله", type: "select", defaultValue: "reception", options: [{ value: "reception", label: "پذیرش" }, { value: "inspection", label: "بازدید" }, { value: "repair", label: "تعمیر" }, { value: "delivery", label: "تحویل" }] }, { name: "caption", label: "توضیح" }, { name: "customer_visible", label: "نمایش به مشتری", type: "switch", defaultValue: true }]} />}</CardHeader>
            <CardContent>{o.photos?.length ? <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{o.photos.map((p: any) => (
              <div key={p.id} className="space-y-1"><a href={p.url} target="_blank" rel="noreferrer"><img src={p.url} alt={p.caption || "تصویر تعمیر"} className="aspect-square w-full rounded-lg object-cover" /></a>
                {editable && <ActionButton label="حذف" size="xs" variant="ghost" method="DELETE" confirm="حذف تصویر؟" path={`${base}/photos/${p.id}/`} onDone={done} />}</div>))}</div> : <p className="text-sm text-muted-foreground">تصویری ثبت نشده است.</p>}</CardContent></Card>
        </div>

        <div className="space-y-6">
          <VehicleSummaryCard vehicleId={o.vehicle} />
          <Card><CardHeader><CardTitle>اطلاعات پذیرش</CardTitle>{editable && <Button size="sm" variant="ghost" onClick={() => setEdit((v) => !v)}>{edit ? "بستن" : "ویرایش"}</Button>}</CardHeader><CardContent>
            {edit ? <FormBuilder columns={1} fields={infoFields} initial={o} onCancel={() => setEdit(false)} onSubmit={async (b) => { try { await patch(`${base}/`, b); toast.success("ذخیره شد."); setEdit(false); done(); } catch (e: any) { toast.error(e.message); throw e; } }} /> : (
              <KeyValue cols={1} items={[["مشتری", <span key="c">{o.customer?.full_name} <span className="ltr text-xs">{o.customer?.phone}</span></span>], ["کارکرد ورود", formatKm(o.mileage_in)], ["سطح سوخت", o.fuel_level != null ? `${formatNumber(o.fuel_level)}٪` : "—"],
                ["مشکل اعلامی", o.reported_issue || "—"], ["آسیب ظاهری", o.visible_damage || "—"], ["مکانیک", o.mechanic_name || "—"], ["پذیرش", jDateTime(o.received_at)], ["تحویل وعده‌داده‌شده", jDateTime(o.promised_at)],
                ["یادداشت داخلی", o.internal_notes || "—"], ["گارانتی", o.warranty_days ? `${formatNumber(o.warranty_days)} روز` : "—"]]} />)}
          </CardContent></Card>
          {o.final_invoice && inv.data && (
            <Card><CardHeader><CardTitle>فاکتور نهایی</CardTitle><StatusBadge status={inv.data.status} label={inv.data.status_display} /></CardHeader><CardContent className="space-y-2">
              <p className="flex justify-between text-sm"><span>مبلغ</span><Money value={inv.data.total} strong /></p><p className="flex justify-between text-sm"><span>مانده</span><Money value={inv.data.balance_due} /></p>
              <LinkButton href={`/mechanic/invoices/${inv.data.id}`}><Receipt /> مشاهده و ثبت پرداخت</LinkButton></CardContent></Card>
          )}
          <Card><CardHeader><CardTitle>روند سفارش</CardTitle></CardHeader><CardContent><OrderTimeline history={(o.history ?? []).map((h: any) => ({ ...h, note: h.note || h.to_status }))} /></CardContent></Card>
        </div>
      </div>
    </>
  );
}

const RESULTS = [["na", "بررسی نشد"], ["ok", "سالم"], ["attention", "نیازمند توجه"], ["urgent", "فوری"]];

function InspectionEditor({ ins, base, onChange }: { ins: any; base: string; onChange: () => void }) {
  const [diag, setDiag] = useState(ins.diagnostic_results ?? "");
  const [rec, setRec] = useState(ins.recommendations ?? "");
  const save = (body: any, msg = "ذخیره شد.") => patch(`${base}/inspections/${ins.id}/`, body).then(() => { toast.success(msg); onChange(); }).catch((e) => toast.error(e.message));
  const sections = Array.from(new Set<string>(ins.items.map((i: any) => i.section)));
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted-foreground">{ins.inspector_name} · {jDateTime(ins.created_at)} {ins.is_completed && <Badge tone="success">تکمیل شده</Badge>}</p>
      {sections.map((sec) => (
        <div key={sec}><h4 className="mb-1.5 text-sm font-bold">{sec}</h4>
          <ul className="grid gap-1.5 sm:grid-cols-2">{ins.items.filter((i: any) => i.section === sec).map((i: any) => (
            <li key={i.id} className="flex items-center justify-between gap-2 rounded-lg bg-muted/50 px-3 py-1.5 text-sm"><span>{i.label}</span>
              <NativeSelect aria-label={i.label} className="h-8 w-32 text-xs" value={i.result} onChange={(e) => save({ items: [{ id: i.id, result: e.target.value, note: i.note }] }, "نتیجه ثبت شد.")}>
                {RESULTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</NativeSelect></li>))}</ul></div>
      ))}
      <div className="grid gap-3 sm:grid-cols-2">
        <div><Label htmlFor={`d${ins.id}`}>نتیجه عیب‌یابی</Label><textarea id={`d${ins.id}`} className="min-h-20 w-full rounded-lg border bg-card p-2 text-sm" value={diag} onChange={(e) => setDiag(e.target.value)} /></div>
        <div><Label htmlFor={`r${ins.id}`}>توصیه‌ها</Label><textarea id={`r${ins.id}`} className="min-h-20 w-full rounded-lg border bg-card p-2 text-sm" value={rec} onChange={(e) => setRec(e.target.value)} /></div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onClick={() => save({ diagnostic_results: diag, recommendations: rec })}>ذخیره گزارش</Button>
        {!ins.is_completed && <Button size="sm" onClick={() => save({ diagnostic_results: diag, recommendations: rec, is_completed: true }, "بازدید تکمیل شد.")}>تکمیل بازدید</Button>}
        <AddInspectionItem onAdd={(section, label) => save({ add_item: { section, label } }, "مورد افزوده شد.")} />
      </div>
    </div>
  );
}

function AddInspectionItem({ onAdd }: { onAdd: (section: string, label: string) => void }) {
  const [label, setLabel] = useState("");
  return (
    <span className="flex gap-1.5">
      <Input aria-label="مورد جدید بازدید" placeholder="مورد جدید..." className="h-9 w-44" value={label} onChange={(e) => setLabel(e.target.value)} />
      <Button size="sm" variant="ghost" disabled={!label.trim()} onClick={() => { onAdd("سایر", label.trim()); setLabel(""); }}><Plus /></Button>
    </span>
  );
}

/* ------------------------------------------------------------------ customers */

export function MechanicCustomers() {
  const [q, setQ] = useState("");
  const d = useApi<any[]>("/workshops/me/customers/", q ? { q } : undefined);
  return (
    <>
      <PageHeader title="مشتریان و خودروها" description="مشتریانی که به شما دسترسی داده‌اند یا سابقه نوبت/تعمیر دارند" actions={<Input aria-label="جستجو" placeholder="نام یا موبایل..." value={q} onChange={(e) => setQ(e.target.value)} className="w-56" />} />
      <Card>
        {d.error ? <ErrorState message={(d.error as Error).message} onRetry={() => d.refetch()} /> : (
          <DataTable loading={d.isLoading} rows={d.data} columns={[{ key: "full_name", header: "مشتری" }, { key: "phone", header: "موبایل", render: (r: any) => <span className="ltr">{r.phone}</span> },
            { key: "visits", header: "مراجعات", render: (r: any) => formatNumber(r.visits) }, money("spent", "جمع پرداختی"), { key: "last_visit", header: "آخرین مراجعه", hideOnMobile: true, render: (r: any) => jDate(r.last_visit) },
            { key: "vehicles", header: "خودروها", render: (r: any) => <div className="flex flex-wrap gap-1.5">{r.vehicles.map((v: any) => <Link key={v.id} href={`/mechanic/customers/vehicles/${v.id}`} className="rounded-full border px-2 py-0.5 text-xs hover:border-primary hover:text-primary">{v.name}</Link>)}</div> }]} />
        )}
      </Card>
    </>
  );
}

export function MechanicCustomerVehicle({ id }: { id: string }) {
  const q = useApi<any>(`/workshops/me/vehicles/${id}/`);
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const d = q.data;
  const v = d.vehicle ?? {};
  return (
    <>
      <PageHeader title={v.display_name || v.name || "خودرو"} back="/mechanic/customers" description={v.plate ? `پلاک ${v.plate}` : undefined} actions={<LinkButton href="/mechanic/reception" variant="default" size="default"><Wrench /> پذیرش</LinkButton>} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>مشخصات</CardTitle></CardHeader><CardContent><KeyValue cols={1} items={[["مالک", d.owner?.full_name ?? "—"], ["کارکرد فعلی", formatKm(v.current_mileage)], ["سال", v.year ?? "—"], ["سوخت", v.fuel_type_display ?? "—"], ["گیربکس", v.transmission_display ?? "—"]]} /></CardContent></Card>
        <Card><CardHeader><CardTitle>برنامه سرویس</CardTitle></CardHeader>
          <ul className="divide-y">{(d.schedules ?? []).length === 0 ? <li><EmptyState title="برنامه‌ای ثبت نشده" /></li> : d.schedules.map((s: any) => (
            <li key={s.id} className="flex items-center justify-between p-3 text-sm"><span>{s.item_name ?? s.item}</span><StatusBadge status={s.status} label={s.status_display ?? s.status} /></li>))}</ul></Card>
        <div className="lg:col-span-2"><h2 className="section-title mb-3">قطعات خودرو</h2><VehiclePartsList parts={d.parts ?? []} vehicleId={id} marketBase="/mechanic/marketplace" /></div>
        <Card className="lg:col-span-2"><CardHeader><CardTitle>سوابق سرویس</CardTitle></CardHeader>
          <DataTable rows={d.records ?? []} columns={[{ key: "title", header: "عنوان" }, { key: "service_date", header: "تاریخ", render: (r: any) => jDate(r.service_date) }, { key: "mileage", header: "کارکرد", render: (r: any) => formatKm(r.mileage) }, money("total", "هزینه")]} /></Card>
      </div>
    </>
  );
}

export { bool, XCircle };
