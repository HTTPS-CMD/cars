"use client";

import { PageHeader } from "@/components/shared/page";
import { BuyerOrders } from "@/features/finance/buyer";

export default function Page() {
  return <><PageHeader title="سفارش‌های قطعه" /><BuyerOrders base="/customer/orders" /></>;
}
