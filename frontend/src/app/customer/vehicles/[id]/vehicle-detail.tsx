"use client";

import { Car, Copy, FileUp, Link2, Pencil, Plus, Share2, Trash2, UserRoundCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { FormBuilder } from "@/components/forms/form-builder";
import { ConfirmButton } from "@/components/shared/confirm";
import { Money, Plate } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { VehiclePartsList } from "@/features/workshops/vehicle-parts";
import { DataTable } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Card, CardContent, CardHeader, CardTitle, Progress } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { MileageUpdate, ScheduleCard } from "@/features/workshops/vehicle";
import { useApi } from "@/hooks/use-api";
import { api, del, post, toFormData } from "@/lib/api";
import { formatKm, formatNumber, formatToman, jDate, jDateTime, toFaDigits } from "@/lib/format";

export function ServiceRecordList({ vehicleId, canAdd = true }: { vehicleId?: string | number; canAdd?: boolean }) {
  const q = useApi<any>("/maintenance/records/", { vehicle: vehicleId, page_size: 100 });
  const items = useApi<any[]>("/maintenance/items/");
  const cats = useApi<any[]>("/services/categories/");
  const vehicles = useApi<any>(!vehicleId ? "/vehicles/" : null);
  const [open, setOpen] = useState(false);
  const [lines, setLines] = useState<any[]>([{ name: "", item_type: "part", maintenance_item: "", unit_price: "", quantity: 1, specification: "", manufacturer: "" }]);
  const [correct, setCorrect] = useState<any>(null);
  const rows: any[] = q.data?.results ?? [];
  return (
    <div className="space-y-4">
      {canAdd && <div className="flex justify-end"><Button onClick={() => setOpen(true)}><Plus /> ثبت سرویس انجام‌شده</Button></div>}
      {q.isLoading ? <LoadingBlock /> : rows.length === 0 ? <Card><EmptyState title="سابقه سرویسی ثبت نشده است" description="سرویس‌هایی که در تعمیرگاه‌های عضو انجام شود خودکار ثبت می‌شود؛ سرویس‌های قبلی را خودتان اضافه کنید." /></Card> : (
        <ol className="relative space-y-4 border-r-2 border-dashed pr-6">
          {rows.map((r) => (
            <li key={r.id} className="relative">
              <span className="absolute -right-[33px] top-5 h-4 w-4 rounded-full border-4 border-background bg-primary" />
              <Card className="p-4">
                <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
                  <div><p className="font-bold">{r.title}</p><p className="text-xs text-muted-foreground">{jDate(r.service_date)} · {formatKm(r.mileage)} · {r.workshop_name || "—"}{r.mechanic_name && ` · ${r.mechanic_name}`}{!vehicleId && ` · ${r.vehicle_name}`}</p></div>
                  <div className="flex items-center gap-2">{r.is_verified ? <StatusBadge status="verified" label="تأییدشده توسط تعمیرگاه" /> : <StatusBadge status="draft" label={r.source_display} />}<Money value={r.total} strong /></div>
                </div>
                {r.items.length > 0 && (
                  <ul className="mt-3 grid gap-1 text-sm sm:grid-cols-2">{r.items.map((i: any) => (
                    <li key={i.id} className="flex justify-between rounded-md bg-muted/50 px-2 py-1"><span>{i.name}{i.manufacturer && <span className="text-muted-foreground"> · {i.manufacturer}</span>}{i.specification && <span className="text-muted-foreground"> · {i.specification}</span>}{i.part_number && <span className="ltr text-muted-foreground"> · {i.part_number}</span>}</span>
                      <span className="tabular-nums text-muted-foreground">{formatToman(i.total, false)}</span></li>))}</ul>
                )}
                {r.work_performed && <p className="mt-2 whitespace-pre-line text-sm text-muted-foreground">{r.work_performed}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                  {r.labor_cost > 0 && <span>دستمزد: {formatToman(r.labor_cost)}</span>}{r.parts_cost > 0 && <span>· قطعات: {formatToman(r.parts_cost)}</span>}{r.discount > 0 && <span>· تخفیف: {formatToman(r.discount)}</span>}
                  {r.invoice_number && <span>· فاکتور <span className="ltr">{r.invoice_number}</span></span>}
                  {r.warranties?.map((w: any) => <StatusBadge key={w.id} status={w.status} label={`گارانتی تا ${jDate(w.expires_on)}`} />)}
                  {r.attachments?.map((a: any) => <a key={a.id} href={a.url} target="_blank" rel="noreferrer" className="text-primary underline">{a.caption || "پیوست"}</a>)}
                  <span className="flex-1" />
                  {canAdd && <label className="cursor-pointer text-primary"><FileUp className="inline h-3.5 w-3.5" /> پیوست<input type="file" className="sr-only" accept="image/*,application/pdf" onChange={async (e) => {
                    const file = e.target.files?.[0]; if (!file) return;
                    await api(`/maintenance/records/${r.id}/attachments/`, { method: "POST", body: toFormData({ file }) }).then(() => { toast.success("پیوست بارگذاری شد."); q.refetch(); }).catch((er) => toast.error(er.message));
                  }} /></label>}
                  {canAdd && r.is_verified && <button className="cursor-pointer text-primary" onClick={() => setCorrect(r)}>درخواست اصلاح</button>}
                  {canAdd && !r.is_verified && <ConfirmButton variant="ghost" title="حذف این سابقه؟" onConfirm={async () => { await del(`/maintenance/records/${r.id}/`); q.refetch(); }}><Trash2 className="text-destructive" /></ConfirmButton>}
                </div>
              </Card>
            </li>
          ))}
        </ol>
      )}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="ثبت سرویس انجام‌شده" size="xl">
          <FormBuilder fields={[
            ...(!vehicleId ? [{ name: "vehicle", label: "خودرو", type: "select" as const, required: true, options: (vehicles.data?.results ?? []).map((v: any) => ({ value: v.id, label: v.display_name })) }] : []),
            { name: "title", label: "عنوان", required: true, placeholder: "مثلاً تعویض روغن و فیلتر" }, { name: "service_date", label: "تاریخ سرویس", type: "date", required: true },
            { name: "mileage", label: "کارکرد هنگام سرویس (کیلومتر)", type: "number", required: true }, { name: "workshop_name", label: "محل انجام سرویس" },
            { name: "category", label: "دسته خدمت", type: "select", options: (cats.data ?? []).map((c) => ({ value: c.id, label: c.name })) },
            { name: "discount", label: "تخفیف", type: "money" }, { name: "work_performed", label: "شرح کار", type: "textarea" },
          ]} onSubmit={async (body) => {
            const items = lines.filter((l) => l.name).map((l) => ({ ...l, maintenance_item: l.maintenance_item || null, unit_price: Number(l.unit_price || 0), quantity: Number(l.quantity || 1) }));
            await post("/maintenance/records/", { ...body, vehicle: vehicleId ?? body.vehicle, items });
            toast.success("سابقه سرویس ثبت شد و برنامه سرویس به‌روز شد.");
            setOpen(false); q.refetch();
          }} />
          <div className="mt-6 space-y-2 border-t pt-4">
            <p className="text-sm font-bold">اقلام تعویضی و مواد مصرفی</p>
            {lines.map((l, i) => (
              <div key={i} className="grid gap-2 sm:grid-cols-[1.4fr_1fr_1fr_0.6fr_1fr_auto]">
                <input className="h-9 rounded-lg border px-2 text-sm" placeholder="نام قطعه / خدمت" aria-label="نام" value={l.name} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
                <select className="h-9 rounded-lg border px-2 text-sm" aria-label="مورد سرویس" value={l.maintenance_item} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, maintenance_item: e.target.value } : x)))}>
                  <option value="">مورد سرویس (اختیاری)</option>{items.data?.map((it) => <option key={it.id} value={it.id}>{it.name}</option>)}</select>
                <input className="h-9 rounded-lg border px-2 text-sm" placeholder="برند / مشخصات (مثلاً 10W-40)" aria-label="مشخصات" value={l.specification} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, specification: e.target.value } : x)))} />
                <input className="h-9 rounded-lg border px-2 text-sm" placeholder="تعداد" aria-label="تعداد" inputMode="numeric" value={l.quantity} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, quantity: e.target.value } : x)))} />
                <input className="h-9 rounded-lg border px-2 text-sm" placeholder="قیمت واحد (تومان)" aria-label="قیمت" dir="ltr" inputMode="numeric" value={l.unit_price} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, unit_price: e.target.value.replace(/\D/g, "") } : x)))} />
                <Button size="icon-sm" variant="ghost" aria-label="حذف ردیف" onClick={() => setLines(lines.filter((_, j) => j !== i))}><Trash2 /></Button>
              </div>
            ))}
            <Button size="sm" variant="outline" onClick={() => setLines([...lines, { name: "", item_type: "part", maintenance_item: "", unit_price: "", quantity: 1, specification: "" }])}><Plus /> ردیف جدید</Button>
          </div>
        </DialogContent>
      </Dialog>
      <Dialog open={!!correct} onOpenChange={(o) => !o && setCorrect(null)}>
        <DialogContent title="درخواست اصلاح سابقه تأییدشده" description="سوابق تأییدشده مستقیم ویرایش نمی‌شوند؛ درخواست شما توسط مدیریت بررسی و در لاگ ممیزی ثبت می‌شود." size="md">
          {correct && <FormBuilder initial={{ title: correct.title, mileage: correct.mileage }} fields={[{ name: "title", label: "عنوان صحیح" }, { name: "mileage", label: "کارکرد صحیح", type: "number" }, { name: "reason", label: "دلیل اصلاح", type: "textarea", required: true }]}
            onSubmit={async (b) => {
              const changes: any = {};
              if (b.title !== correct.title) changes.title = b.title;
              if (Number(b.mileage) !== correct.mileage) changes.mileage = b.mileage;
              await post(`/maintenance/records/${correct.id}/correction/`, { changes, reason: b.reason });
              toast.success("درخواست اصلاح ثبت شد."); setCorrect(null);
            }} />}
        </DialogContent>
      </Dialog>
    </div>
  );
}

export function VehicleDetail({ id, tab = "overview" }: { id: string; tab?: string }) {
  const router = useRouter();
  const q = useApi<any>(`/vehicles/${id}/`);
  const schedules = useApi<any[]>("/maintenance/schedules/", { vehicle: id });
  const docs = useApi<any[]>(`/vehicles/${id}/documents/`);
  const grants = useApi<any[]>(`/vehicles/${id}/grants/`);
  const links = useApi<any[]>(`/vehicles/${id}/share-links/`);
  const logs = useApi<any[]>(`/vehicles/${id}/mileage-logs/`);
  const parts = useApi<any[]>(`/vehicles/${id}/parts/`);
  const [docOpen, setDocOpen] = useState(false);
  const [transferOpen, setTransferOpen] = useState(false);
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const v = q.data;
  const refreshAll = () => { q.refetch(); schedules.refetch(); logs.refetch(); };
  return (
    <>
      <PageHeader title={v.display_name} back="/customer/vehicles" description={`${v.brand_name} ${v.model_name} ${v.trim_name} · ${toFaDigits(v.year)}`}
        actions={<>
          <Button asChild variant="outline"><Link href={`/customer/vehicles/${id}/edit`}><Pencil /> ویرایش</Link></Button>
          <Button asChild><Link href={`/customer/workshops?vehicle=${id}`}>رزرو سرویس</Link></Button>
          <ConfirmButton variant="ghost" size="default" title="حذف خودرو؟" description="سوابق برای حفظ تاریخچه به‌صورت بایگانی نگهداری می‌شود." confirmText="حذف"
            onConfirm={async () => { try { await del(`/vehicles/${id}/`); toast.success("خودرو حذف شد."); router.push("/customer/vehicles"); } catch (e: any) { toast.error(e.message); throw e; } }}><Trash2 className="text-destructive" /></ConfirmButton>
        </>} />
      <Tabs defaultValue={tab}>
        <TabsList>
          <TabsTrigger value="overview">مشخصات</TabsTrigger><TabsTrigger value="parts">قطعات خودرو{parts.data?.length ? ` (${formatNumber(parts.data.length)})` : ""}</TabsTrigger><TabsTrigger value="maintenance">برنامه سرویس</TabsTrigger><TabsTrigger value="history">سوابق سرویس</TabsTrigger>
          <TabsTrigger value="documents">مدارک</TabsTrigger><TabsTrigger value="access">دسترسی و اشتراک</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
            <Card><CardContent className="space-y-5">
              <div className="flex items-center gap-4">
                <div className="relative grid h-24 w-32 shrink-0 place-items-center overflow-hidden rounded-xl bg-primary-soft">{v.image ? <img src={v.image} alt="" className="absolute inset-0 h-full w-full object-cover" /> : <Car className="h-10 w-10 text-primary/50" />}</div>
                <div className="flex-1"><p className="text-sm text-muted-foreground">شاخص سلامت نگهداری</p><div className="mt-1 flex items-center gap-3"><Progress value={v.health} tone={v.health > 75 ? "success" : v.health > 45 ? "warning" : "danger"} /><span className="font-bold">{formatNumber(v.health)}٪</span></div></div>
              </div>
              <KeyValue items={[["پلاک", <Plate key="p" value={v.plate} />], ["کارکرد فعلی", formatKm(v.current_mileage)], ["سوخت", v.fuel_type_display], ["گیربکس", v.transmission_display],
                ["موتور", v.engine_name || "—"], ["حجم موتور", v.engine_capacity_cc ? `${formatNumber(v.engine_capacity_cc)} سی‌سی` : "—"], ["رنگ", v.color || "—"], ["تاریخ خرید", jDate(v.purchase_date)],
                ["شماره شاسی", <span className="ltr" key="v">{v.vin_masked || "—"}</span>], ["شماره موتور", <span className="ltr" key="e">{v.engine_number_masked || "—"}</span>]]} />
              {v.notes && <p className="text-sm text-muted-foreground">{v.notes}</p>}
            </CardContent></Card>
            <div className="space-y-4">
              <Card><CardHeader><CardTitle>به‌روزرسانی کارکرد</CardTitle></CardHeader><CardContent className="space-y-3"><MileageUpdate vehicle={v} onDone={refreshAll} />
                <p className="text-xs text-muted-foreground">آخرین به‌روزرسانی: {jDateTime(v.mileage_updated_at)}</p></CardContent></Card>
              <Card><CardHeader><CardTitle>سابقه کارکرد</CardTitle></CardHeader><ul className="max-h-64 divide-y overflow-y-auto text-sm">{logs.data?.map((l) => (
                <li key={l.id} className="flex justify-between px-5 py-2"><span className="tabular-nums">{formatKm(l.mileage)}</span><span className="text-xs text-muted-foreground">{l.source === "workshop" ? "تعمیرگاه" : "مالک"} · {jDate(l.created_at)}</span></li>))}</ul></Card>
            </div>
          </div>
        </TabsContent>
        <TabsContent value="parts">
          {parts.isLoading ? <LoadingBlock /> : parts.error ? <ErrorState message={(parts.error as Error).message} /> : (
            <VehiclePartsList parts={parts.data ?? []} vehicleId={id} editable marketBase="/customer/marketplace" onChange={() => parts.refetch()} />
          )}
        </TabsContent>
        <TabsContent value="maintenance">
          {schedules.isLoading ? <LoadingBlock /> : !schedules.data?.length ? <Card><EmptyState title="قاعده سرویسی برای این خودرو تعریف نشده" /></Card> : (
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{schedules.data.map((s) => <ScheduleCard key={s.id} s={s} />)}</div>
          )}
        </TabsContent>
        <TabsContent value="history"><ServiceRecordList vehicleId={id} /></TabsContent>
        <TabsContent value="documents">
          <Card>
            <CardHeader><CardTitle>مدارک خودرو</CardTitle><Button size="sm" onClick={() => setDocOpen(true)}><FileUp /> افزودن مدرک</Button></CardHeader>
            <DataTable rows={docs.data} loading={docs.isLoading} columns={[{ key: "title", header: "عنوان" }, { key: "kind_display", header: "نوع" }, { key: "expires_on", header: "اعتبار تا", render: (r: any) => jDate(r.expires_on) },
              { key: "url", header: "فایل", render: (r: any) => <a className="text-primary underline" href={r.url} target="_blank" rel="noreferrer">مشاهده</a> }]}
              actions={(r: any) => <Button size="icon-sm" variant="ghost" aria-label="حذف" onClick={() => del(`/vehicles/${id}/documents/${r.id}/`).then(() => docs.refetch())}><Trash2 className="text-destructive" /></Button>}
              empty={<EmptyState title="مدرکی بارگذاری نشده" description="بیمه‌نامه، معاینه فنی و کارت خودرو را نگهداری کنید." />} />
          </Card>
          <Dialog open={docOpen} onOpenChange={setDocOpen}><DialogContent title="بارگذاری مدرک">
            <FormBuilder fields={[{ name: "title", label: "عنوان", required: true }, { name: "kind", label: "نوع", type: "select", required: true, options: [["insurance", "بیمه‌نامه"], ["inspection", "معاینه فنی"], ["card", "کارت خودرو"], ["deed", "سند"], ["other", "سایر"]].map(([value, label]) => ({ value, label })) },
              { name: "expires_on", label: "تاریخ انقضا", type: "date" }, { name: "file", label: "فایل (تصویر یا PDF)", type: "file", required: true }]}
              onSubmit={async (b) => { await api(`/vehicles/${id}/documents/`, { method: "POST", body: b }); toast.success("مدرک بارگذاری شد."); setDocOpen(false); docs.refetch(); }} />
          </DialogContent></Dialog>
        </TabsContent>
        <TabsContent value="access">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card><CardHeader><CardTitle>تعمیرگاه‌های دارای دسترسی</CardTitle></CardHeader>
              <DataTable rows={grants.data} loading={grants.isLoading} columns={[{ key: "workshop_name", header: "تعمیرگاه" }, { key: "expires_at", header: "انقضا", render: (r: any) => jDate(r.expires_at) },
                { key: "is_active", header: "وضعیت", render: (r: any) => <StatusBadge status={r.is_active ? "active" : "expired"} label={r.is_active ? "فعال" : "غیرفعال"} /> }]}
                actions={(r: any) => r.is_active ? <ConfirmButton variant="ghost" title="لغو دسترسی تعمیرگاه؟" onConfirm={async () => { await post(`/vehicles/${id}/grants/${r.id}/revoke/`); grants.refetch(); }}>لغو</ConfirmButton> : null}
                empty={<EmptyState title="دسترسی فعالی وجود ندارد" description="با رزرو نوبت، تعمیرگاه به‌صورت موقت به سوابق خودرو دسترسی پیدا می‌کند." />} />
            </Card>
            <div className="space-y-4">
              <Card><CardHeader><CardTitle>اشتراک گزارش سوابق</CardTitle><Button size="sm" variant="secondary" onClick={() => post(`/vehicles/${id}/share-links/`, { days: 7 }).then(() => { links.refetch(); toast.success("لینک ۷ روزه ساخته شد."); })}><Share2 /> ساخت لینک</Button></CardHeader>
                <ul className="divide-y">{!links.data?.length && <li><EmptyState icon={Link2} title="لینکی ساخته نشده" description="گزارش سوابق را برای خریدار یا کارشناس ارسال کنید (بدون شماره شاسی)." /></li>}
                  {links.data?.map((l) => (
                    <li key={l.id} className="flex items-center justify-between gap-2 px-5 py-3 text-sm"><span className="min-w-0"><span className="ltr block truncate text-xs">{l.url}</span><span className="text-xs text-muted-foreground">انقضا {jDate(l.expires_at)} · {formatNumber(l.views)} بازدید</span></span>
                      {!l.revoked_at ? <span className="flex gap-1"><Button size="icon-sm" variant="ghost" aria-label="کپی" onClick={() => { navigator.clipboard.writeText(l.url); toast.success("کپی شد."); }}><Copy /></Button>
                        <Button size="sm" variant="ghost" onClick={() => post(`/vehicles/${id}/share-links/${l.id}/revoke/`).then(() => links.refetch())}>لغو</Button></span> : <StatusBadge status="void" label="لغو شده" />}</li>))}</ul></Card>
              <Card><CardHeader><CardTitle>انتقال مالکیت</CardTitle></CardHeader><CardContent className="space-y-3 text-sm text-muted-foreground">
                <p>پس از فروش خودرو، آن را به حساب مالک جدید منتقل کنید. انتقال پس از تأیید گیرنده انجام می‌شود.</p>
                <Button variant="outline" onClick={() => setTransferOpen(true)}><UserRoundCheck /> شروع انتقال</Button></CardContent></Card>
            </div>
          </div>
          <Dialog open={transferOpen} onOpenChange={setTransferOpen}><DialogContent title="انتقال مالکیت خودرو" size="sm">
            <FormBuilder columns={1} submitText="ارسال درخواست" fields={[{ name: "to_phone", label: "شماره موبایل مالک جدید", type: "phone", required: true }, { name: "include_history", label: "انتقال سوابق سرویس", type: "switch", defaultValue: true }]}
              onSubmit={async (b) => { await post(`/vehicles/${id}/transfer/`, b); toast.success("درخواست انتقال ارسال شد."); setTransferOpen(false); }} />
          </DialogContent></Dialog>
        </TabsContent>
      </Tabs>
    </>
  );
}
