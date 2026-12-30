"use client";

import { use } from "react";

import { BuyerOrderDetail } from "@/features/finance/buyer";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <BuyerOrderDetail id={id} base="/mechanic/orders" reviewable />;
}
