"use client";

import { use } from "react";

import { TicketDetail } from "@/features/common/account";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <TicketDetail id={id} back="/admin/tickets" endpoint="/admin/tickets/" staff />;
}
