"use client";

import { AlertCircle, CheckCircle2, XCircle } from "lucide-react";
import Link from "next/link";
import { use, useState } from "react";
import { toast } from "sonner";

import { ConfirmButton } from "@/components/shared/confirm";
import { Money } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { OrderTimeline, PayDialog, ReviewBox } from "@/features/finance/buyer";
import { RepairStepper, RepairTotals } from "@/features/workshops/repair-common";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatKm, formatNumber, formatToman, jDateTime } from "@/lib/format";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const q = useApi<any>(`/repairs/${id}/`);
  const inv = useApi<any>(q.data?.final_invoice ? `/finance/invoices/${q.data.final_invoice}/` : null);
  const [note, setNote] = useState("");
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const o = q.data;
  const decide = async (approve: boolean) => {
    try {
      await post(`/repairs/${o.id}/${approve ? "approve" : "reject"}-estimate/`, { note });
      toast.success(approve ? "برآورد تأیید شد؛ تعمیرگاه کار را آغاز می‌کند." : "برآورد رد شد.");
      q.refetch();
    } catch (e: any) {
      toast.error(e.message);
      throw e;
    }
  };
  const estimate = o.estimates?.find((e: any) => e.decision === "pending");
  return (
    <>
      <PageHeader title={`سفارش تعمیر ${o.number}`} back="/customer/repairs" description={`${o.workshop_name} · ${o.vehicle_name}`} actions={<StatusBadge status={o.status} label={o.status_display} />} />
      <Card className="mb-6 p-4"><RepairStepper status={o.status} /></Card>
      {o.approval_status === "pending" && (
        <Card className="mb-6 border-warning/40 bg-warning-soft/60">
          <CardContent className="space-y-3">
            <p className="flex items-center gap-2 font-bold text-warning"><AlertCircle className="h-5 w-5" /> برآورد هزینه در انتظار تأیید شماست — {formatToman(o.total)}</p>
            <p className="text-sm">تعمیرگاه بدون تأیید شما مجاز به ادامه کار نیست. {estimate?.customer_note}</p>
            <Textarea aria-label="یادداشت برای تعمیرگاه" placeholder="یادداشت (اختیاری)" value={note} onChange={(e) => setNote(e.target.value)} className="bg-card" />
            <div className="flex gap-2">
              <ConfirmButton variant="success" size="default" title="تأیید برآورد هزینه؟" description={`مبلغ ${formatToman(o.total)}`} onConfirm={() => decide(true)}><CheckCircle2 /> تأیید برآورد</ConfirmButton>
              <ConfirmButton variant="outline" size="default" title="رد برآورد؟" onConfirm={() => decide(false)}><XCircle /> رد برآورد</ConfirmButton>
            </div>
          </CardContent>
        </Card>
      )}
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>اقلام و هزینه‌ها</CardTitle>{o.requires_reapproval && <Badge tone="warning">نیازمند تأیید مجدد</Badge>}</CardHeader>
            <DataTable rows={o.items} columns={[{ key: "item_type_display", header: "نوع" }, { key: "description", header: "شرح", render: (r: any) => <>{r.description}{r.part_brand && <span className="text-xs text-muted-foreground"> · {r.part_brand}</span>}{r.added_after_approval && <Badge tone="warning" className="mr-1">جدید</Badge>}</> },
              { key: "quantity", header: "تعداد", render: (r: any) => formatNumber(Number(r.quantity)) }, { key: "unit_price", header: "مبلغ واحد", render: (r: any) => <Money value={r.unit_price} /> },
              { key: "total", header: "جمع", render: (r: any) => <Money value={r.total} strong /> }]} empty={<EmptyState title="هنوز قلمی ثبت نشده" />} />
            <div className="border-t p-4"><RepairTotals o={o} /></div></Card>
          {o.inspections?.map((ins: any) => (
            <Card key={ins.id}><CardHeader><CardTitle>گزارش بازدید فنی</CardTitle><span className="text-xs text-muted-foreground">{ins.inspector_name} · {jDateTime(ins.created_at)}</span></CardHeader>
              <CardContent className="space-y-3">
                {ins.diagnostic_results && <p className="text-sm"><b>نتیجه عیب‌یابی: </b>{ins.diagnostic_results}</p>}
                {ins.recommendations && <p className="text-sm"><b>توصیه‌ها: </b>{ins.recommendations}</p>}
                <ul className="grid gap-1.5 sm:grid-cols-2">{ins.items.filter((i: any) => i.result !== "na").map((i: any) => (
                  <li key={i.id} className="flex items-center justify-between rounded-lg bg-muted/50 px-3 py-1.5 text-sm"><span>{i.label}</span><StatusBadge status={i.result === "ok" ? "ok" : i.result === "urgent" ? "overdue" : "upcoming"} label={i.result_display} /></li>))}</ul>
              </CardContent></Card>
          ))}
          {o.photos?.length > 0 && <Card><CardHeader><CardTitle>تصاویر</CardTitle></CardHeader><CardContent className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {o.photos.map((p: any) => <a key={p.id} href={p.url} target="_blank" rel="noreferrer"><img src={p.url} alt={p.caption || "تصویر تعمیر"} className="aspect-square w-full rounded-lg object-cover" /></a>)}</CardContent></Card>}
        </div>
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>اطلاعات پذیرش</CardTitle></CardHeader><CardContent><KeyValue cols={1} items={[["کارکرد ورود", formatKm(o.mileage_in)], ["مشکل اعلامی", o.reported_issue || "—"],
            ["مکانیک", o.mechanic_name || "—"], ["تلفن تعمیرگاه", <span className="ltr" key="t">{o.workshop_phone || "—"}</span>], ["زمان تحویل وعده‌داده‌شده", jDateTime(o.promised_at)],
            ["یادداشت تعمیرگاه", o.customer_notes || "—"], ["گارانتی خدمات", o.warranty_days ? `${formatNumber(o.warranty_days)} روز` : "—"]]} /></CardContent></Card>
          {o.final_invoice && inv.data && (
            <Card><CardHeader><CardTitle>فاکتور نهایی</CardTitle><StatusBadge status={inv.data.status} label={inv.data.status_display} /></CardHeader><CardContent className="space-y-3">
              <p className="flex justify-between text-sm"><span>مبلغ</span><Money value={inv.data.total} strong /></p><p className="flex justify-between text-sm"><span>مانده</span><Money value={inv.data.balance_due} /></p>
              <div className="flex gap-2">{inv.data.balance_due > 0 && <PayDialog target={{ invoice: inv.data.id }} amount={inv.data.balance_due} onPaid={() => { inv.refetch(); q.refetch(); }} />}
                <Button asChild variant="outline"><Link href={`/customer/invoices/${inv.data.id}`}>مشاهده فاکتور</Link></Button></div>
            </CardContent></Card>
          )}
          <Card><CardHeader><CardTitle>روند تعمیر</CardTitle></CardHeader><CardContent><OrderTimeline history={o.history.map((h: any) => ({ ...h, note: h.note || h.to_status }))} /></CardContent></Card>
          {["ready", "delivered"].includes(o.status) && !o.has_review && <ReviewBox target={{ repair_order: o.id }} onDone={() => q.refetch()} />}
        </div>
      </div>
    </>
  );
}
