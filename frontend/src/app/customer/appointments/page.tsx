"use client";

import { CalendarClock, Plus } from "lucide-react";
import Link from "next/link";

import { EmptyState, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { formatToman, jDateTime } from "@/lib/format";

export default function Page() {
  return (
    <>
      <PageHeader title="نوبت‌های من" actions={<Button asChild><Link href="/customer/workshops"><Plus /> رزرو نوبت</Link></Button>} />
      <ResourceList endpoint="/appointments/" searchable={false} rowHref={(r: any) => `/customer/appointments/${r.id}`}
        filters={[{ name: "when", label: "زمان", options: [{ value: "upcoming", label: "پیش رو" }, { value: "past", label: "گذشته" }] },
          { name: "status", label: "وضعیت", options: [["pending", "در انتظار تأیید"], ["confirmed", "تأیید شده"], ["completed", "انجام شده"], ["cancelled", "لغو شده"], ["rejected", "رد شده"]].map(([value, label]) => ({ value, label })) }]}
        columns={[
          { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "workshop_name", header: "تعمیرگاه" },
          { key: "service_name", header: "خدمت" }, { key: "vehicle_name", header: "خودرو", hideOnMobile: true }, { key: "starts_at", header: "زمان", render: (r: any) => jDateTime(r.starts_at) },
          { key: "estimated_price", header: "برآورد", render: (r: any) => (r.estimated_price ? formatToman(r.estimated_price) : "—") },
          { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        ]} empty={<EmptyState icon={CalendarClock} title="نوبتی ندارید" />} />
    </>
  );
}
