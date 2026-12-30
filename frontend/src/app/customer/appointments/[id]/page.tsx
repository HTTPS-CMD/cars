"use client";

import Link from "next/link";
import { use, useState } from "react";
import { toast } from "sonner";

import { ConfirmButton } from "@/components/shared/confirm";
import { ErrorState, KeyValue, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { OrderTimeline, ReviewBox } from "@/features/finance/buyer";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatToman, jDateLong, jTime } from "@/lib/format";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const q = useApi<any>(`/appointments/${id}/`);
  const [newTime, setNewTime] = useState("");
  if (q.isLoading) return <LoadingBlock />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const a = q.data;
  const active = ["pending", "confirmed"].includes(a.status);
  return (
    <>
      <PageHeader title={`نوبت ${a.number}`} back="/customer/appointments" actions={<>
        <StatusBadge status={a.status} label={a.status_display} />
        {a.repair_order_id && <Button asChild><Link href={`/customer/repairs/${a.repair_order_id}`}>پیگیری تعمیر</Link></Button>}
        {active && <ConfirmButton variant="outline" title="لغو نوبت؟" reason="optional" onConfirm={async (r) => { await post(`/appointments/${a.id}/cancel/`, { reason: r || "لغو توسط مشتری" }).catch((e) => { toast.error(e.message); throw e; }); toast.success("نوبت لغو شد."); q.refetch(); }}>لغو نوبت</ConfirmButton>}
      </>} />
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card><CardContent>
            <KeyValue items={[["تعمیرگاه", <Link key="w" className="text-primary" href={`/customer/workshops/${encodeURIComponent(a.workshop_slug)}`}>{a.workshop_name}</Link>], ["شعبه", a.branch_name], ["نشانی", a.branch_address],
              ["خدمت", a.service_name], ["خودرو", a.vehicle_name], ["تاریخ", jDateLong(a.starts_at)], ["ساعت", `${jTime(a.starts_at)} تا ${jTime(a.ends_at)}`],
              ["برآورد هزینه", a.estimated_price ? formatToman(a.estimated_price) : "—"], ["نوع", a.at_home ? `در محل: ${a.service_address}` : "مراجعه به تعمیرگاه"],
              ["توضیحات شما", a.customer_notes || "—"], ...(a.rejection_reason ? [["دلیل رد", a.rejection_reason] as [string, string]] : []), ...(a.cancel_reason ? [["دلیل لغو", a.cancel_reason] as [string, string]] : [])]} />
          </CardContent></Card>
          {active && (
            <Card><CardHeader><CardTitle>تغییر زمان نوبت</CardTitle></CardHeader><CardContent className="flex flex-col gap-2 sm:flex-row">
              <JalaliDateTimeInput aria-label="زمان جدید" value={newTime} onChange={setNewTime} />
              <Button disabled={!newTime} onClick={() => post(`/appointments/${a.id}/reschedule/`, { starts_at: new Date(newTime).toISOString() }).then(() => { toast.success("زمان نوبت تغییر کرد."); q.refetch(); }).catch((e) => toast.error(e.message))}>ثبت زمان جدید</Button>
            </CardContent></Card>
          )}
        </div>
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>روند نوبت</CardTitle></CardHeader><CardContent><OrderTimeline history={a.history.map((h: any) => ({ ...h, note: h.note || h.to_status }))} /></CardContent></Card>
          {a.status === "completed" && !a.has_review && <ReviewBox target={{ appointment: a.id }} onDone={() => q.refetch()} />}
        </div>
      </div>
    </>
  );
}
