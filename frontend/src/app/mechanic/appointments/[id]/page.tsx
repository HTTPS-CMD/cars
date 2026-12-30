"use client";

import { use } from "react";

import { MechanicAppointmentDetail } from "@/features/panels/mechanic-core";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <MechanicAppointmentDetail id={id} />;
}
