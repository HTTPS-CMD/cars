"use client";

import { Bell } from "lucide-react";

import { EmptyState, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { post } from "@/lib/api";
import { jDateTime } from "@/lib/format";

export default function Page() {
  return (
    <>
      <PageHeader title="یادآورهای سرویس" description="یادآورها یک‌بار برای هر موعد صادر و از طریق اعلان و پیامک ارسال می‌شوند." />
      <ResourceList endpoint="/maintenance/reminders/" searchable={false}
        filters={[{ name: "kind", label: "نوع", options: [{ value: "upcoming", label: "نزدیک به موعد" }, { value: "overdue", label: "گذشته از موعد" }] }]}
        columns={[
          { key: "item_name", header: "سرویس" }, { key: "vehicle_name", header: "خودرو" },
          { key: "kind", header: "نوع", render: (r: any) => <StatusBadge status={r.kind} label={r.kind_display} /> },
          { key: "message", header: "پیام", hideOnMobile: true }, { key: "created_at", header: "زمان", render: (r: any) => jDateTime(r.created_at) },
          { key: "dismissed_at", header: "وضعیت", render: (r: any) => r.dismissed_at ? "بسته شده" : "فعال" },
        ]}
        rowActions={(r: any, refresh) => !r.dismissed_at ? <Button size="sm" variant="ghost" onClick={() => post(`/maintenance/reminders/${r.id}/dismiss/`).then(refresh)}>انجام شد</Button> : null}
        empty={<EmptyState icon={Bell} title="یادآوری ندارید" />} />
    </>
  );
}
