"use client";

import { useRouter } from "next/navigation";

import { PageHeader } from "@/components/shared/page";
import { Card, CardContent } from "@/components/ui/misc";
import { VehicleForm } from "@/features/workshops/vehicle";

export default function NewVehicle() {
  const router = useRouter();
  return (
    <>
      <PageHeader title="ثبت خودروی جدید" back="/customer/vehicles" description="برنامه سرویس دوره‌ای بر اساس مشخصات و کارکرد خودرو ساخته می‌شود." />
      <Card><CardContent><VehicleForm onSaved={(v) => router.push(`/customer/vehicles/${v.id}`)} /></CardContent></Card>
    </>
  );
}
