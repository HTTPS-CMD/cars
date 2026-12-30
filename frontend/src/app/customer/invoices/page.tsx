"use client";

import { PageHeader } from "@/components/shared/page";
import { InvoiceList } from "@/features/finance/buyer";

export default function Page() {
  return <><PageHeader title="فاکتورها و رسیدها" /><InvoiceList base="/customer/invoices" /></>;
}
