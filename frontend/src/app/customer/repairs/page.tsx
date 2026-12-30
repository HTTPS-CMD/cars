"use client";

import { Wrench } from "lucide-react";

import { Money } from "@/components/shared/misc";
import { EmptyState, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { jDate } from "@/lib/format";

export default function Page() {
  return (
    <>
      <PageHeader title="پیگیری تعمیرات" />
      <ResourceList endpoint="/repairs/" searchable={false} rowHref={(r: any) => `/customer/repairs/${r.id}`} columns={[
        { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "workshop_name", header: "تعمیرگاه" }, { key: "vehicle_name", header: "خودرو" },
        { key: "total", header: "مبلغ", render: (r: any) => <Money value={r.total} /> },
        { key: "approval_status", header: "برآورد", render: (r: any) => r.approval_status === "pending" ? <StatusBadge status="pending" label="منتظر تأیید شما" /> : null },
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> }, { key: "received_at", header: "پذیرش", render: (r: any) => jDate(r.received_at) },
      ]} empty={<EmptyState icon={Wrench} title="سفارش تعمیری ندارید" />} />
    </>
  );
}
