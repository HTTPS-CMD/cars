import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page";
import { Messages } from "@/features/common/account";

export default function Page() {
  return <><PageHeader title="پیام‌ها" /><Suspense><Messages /></Suspense></>;
}
