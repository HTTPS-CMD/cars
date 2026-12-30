"use client";

import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { FormBuilder } from "@/components/forms/form-builder";
import { EmptyState, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { formatNumber, jDate } from "@/lib/format";

export default function Page() {
  const [claim, setClaim] = useState<any>(null);
  return (
    <>
      <PageHeader title="گارانتی‌های من" description="گارانتی قطعات، خدمات و قطعات تعویضی؛ پیش از انقضا یادآوری می‌شود." />
      <ResourceList endpoint="/warranties/" searchable={false}
        filters={[{ name: "status", label: "وضعیت", options: [{ value: "active", label: "فعال" }, { value: "claimed", label: "در حال رسیدگی" }, { value: "expired", label: "منقضی" }] }]}
        columns={[
          { key: "covered_item", header: "مورد تحت پوشش" }, { key: "type_display", header: "نوع" }, { key: "issuer_name", header: "صادرکننده" },
          { key: "vehicle_name", header: "خودرو", hideOnMobile: true }, { key: "expires_on", header: "انقضا", render: (r: any) => `${jDate(r.expires_on)}${r.days_left >= 0 ? ` (${formatNumber(r.days_left)} روز)` : ""}` },
          { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        ]}
        rowActions={(r: any) => r.status === "active" ? <Button size="sm" variant="outline" onClick={() => setClaim(r)}>درخواست گارانتی</Button> : null}
        empty={<EmptyState icon={ShieldCheck} title="گارانتی ثبت‌شده‌ای ندارید" />} />
      <Dialog open={!!claim} onOpenChange={(o) => !o && setClaim(null)}>
        <DialogContent title="ثبت درخواست گارانتی" description={claim?.covered_item}>
          <FormBuilder columns={1} fields={[{ name: "description", label: "شرح مشکل", type: "textarea", required: true }, { name: "attachment", label: "تصویر / مدرک", type: "file" }]}
            onSubmit={async (b) => { await api(`/warranties/${claim.id}/claim/`, { method: "POST", body: b }); toast.success("درخواست گارانتی ثبت شد."); setClaim(null); }} />
        </DialogContent>
      </Dialog>
    </>
  );
}
