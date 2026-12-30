import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page";
import { Marketplace } from "@/features/marketplace/marketplace";

export default function Page() {
  return <><PageHeader title="بازار قطعات" description="خرید مستقیم از تأمین‌کنندگان تأییدشده" /><Suspense><Marketplace base="/mechanic/marketplace" /></Suspense></>;
}
