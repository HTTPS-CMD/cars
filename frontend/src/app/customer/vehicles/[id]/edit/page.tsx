"use client";

import { useRouter } from "next/navigation";
import { use } from "react";

import { LoadingBlock, PageHeader } from "@/components/shared/page";
import { Card, CardContent } from "@/components/ui/misc";
import { VehicleForm } from "@/features/workshops/vehicle";
import { useApi } from "@/hooks/use-api";

export default function EditVehicle({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const q = useApi<any>(`/vehicles/${id}/`);
  return (
    <>
      <PageHeader title="ویرایش خودرو" back={`/customer/vehicles/${id}`} />
      <Card><CardContent>{q.data ? <VehicleForm initial={q.data} onSaved={() => router.push(`/customer/vehicles/${id}`)} /> : <LoadingBlock />}</CardContent></Card>
    </>
  );
}
