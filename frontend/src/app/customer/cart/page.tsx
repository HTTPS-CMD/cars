"use client";

import { PageHeader } from "@/components/shared/page";
import { CartPage } from "@/features/finance/buyer";

export default function Page() {
  return <><PageHeader title="سبد خرید" /><CartPage ordersBase="/customer/orders" marketBase="/customer/marketplace" /></>;
}
