"use client";

import { PageHeader } from "@/components/shared/page";
import { InvoiceList } from "@/features/finance/buyer";

export default function Page() {
  return <><PageHeader title="فاکتورها" description="فاکتورهای صادرشده برای مشتریان" /><InvoiceList base="/mechanic/invoices" endpoint="/finance/invoices/workshop/" /></>;
}
