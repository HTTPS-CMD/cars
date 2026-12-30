"use client";

import { PageHeader } from "@/components/shared/page";
import { BusinessWallet } from "@/features/finance/buyer";

export default function Page() {
  return <><PageHeader title="تسویه حساب" /><BusinessWallet kind="supplier" /></>;
}
