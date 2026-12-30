"use client";

import { use } from "react";

import { SupplierOrderDetail } from "@/features/panels/supplier";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <SupplierOrderDetail id={id} />;
}
