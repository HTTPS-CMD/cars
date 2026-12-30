"use client";

import { PageHeader } from "@/components/shared/page";

import { ServiceRecordList } from "../vehicles/[id]/vehicle-detail";

export default function Page() {
  return <><PageHeader title="سوابق دیجیتال سرویس" description="سوابق همه خودروها؛ سوابق ثبت‌شده توسط تعمیرگاه‌ها قفل و قابل استناد هستند." /><ServiceRecordList /></>;
}
