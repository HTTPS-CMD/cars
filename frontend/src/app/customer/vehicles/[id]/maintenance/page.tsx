"use client";

import { use } from "react";

import { VehicleDetail } from "../vehicle-detail";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <VehicleDetail id={id} tab="maintenance" />;
}
