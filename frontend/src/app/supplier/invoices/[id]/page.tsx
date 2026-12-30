"use client";

import { use } from "react";

import { InvoiceDetail } from "@/features/finance/buyer";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <InvoiceDetail id={id} back="/supplier/invoices" endpoint="/finance/invoices/supplier/" canPay={false} canRecord />;
}
