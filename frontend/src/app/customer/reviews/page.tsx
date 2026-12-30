"use client";

import { Star } from "lucide-react";

import { Rating } from "@/components/shared/misc";
import { EmptyState, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList } from "@/components/tables/resource-list";
import { jDate } from "@/lib/format";

export default function Page() {
  return (
    <>
      <PageHeader title="نظرات من" description="پس از تکمیل هر تعمیر، نوبت یا خرید، از صفحه همان مورد می‌توانید نظر ثبت کنید." />
      <ResourceList endpoint="/reviews/" searchable={false} columns={[
        { key: "target_name", header: "مورد" }, { key: "rating", header: "امتیاز", render: (r: any) => <Rating value={r.rating} /> },
        { key: "comment", header: "نظر", render: (r: any) => <span className="line-clamp-2">{r.comment}</span> }, { key: "response", header: "پاسخ", hideOnMobile: true, render: (r: any) => r.response || "—" },
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> }, { key: "created_at", header: "تاریخ", render: (r: any) => jDate(r.created_at) },
      ]} empty={<EmptyState icon={Star} title="هنوز نظری ثبت نکرده‌اید" />} />
    </>
  );
}
