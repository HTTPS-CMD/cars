"use client";

import { use } from "react";

import { SupplierRfqDetail } from "@/features/panels/supplier";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <SupplierRfqDetail id={id} />;
}
