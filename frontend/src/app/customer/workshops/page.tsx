"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page";
import { WorkshopSearch } from "@/features/workshops/workshop-search";

function Inner() {
  const sp = useSearchParams();
  return <WorkshopSearch detailBase="/customer/workshops" vehicleId={sp.get("vehicle") ?? undefined} />;
}

export default function Page() {
  return <><PageHeader title="یافتن تعمیرگاه و رزرو نوبت" /><Suspense><Inner /></Suspense></>;
}
