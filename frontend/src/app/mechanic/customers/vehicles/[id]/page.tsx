"use client";

import { use } from "react";

import { MechanicCustomerVehicle } from "@/features/panels/mechanic-core";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <MechanicCustomerVehicle id={id} />;
}
