import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page";
import { Marketplace } from "@/features/marketplace/marketplace";

export default function Page() {
  return <><PageHeader title="بازار قطعات یدکی" description="قطعات سازگار با خودروی خود را پیدا کنید." /><Suspense><Marketplace base="/customer/marketplace" /></Suspense></>;
}
