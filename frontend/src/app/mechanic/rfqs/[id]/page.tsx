"use client";

import { use } from "react";

import { RfqDetail } from "@/features/panels/business";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <RfqDetail id={id} back="/mechanic/rfqs" ordersBase="/mechanic/orders" />;
}
