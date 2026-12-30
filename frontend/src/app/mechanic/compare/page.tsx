"use client";

import { PageHeader } from "@/components/shared/page";
import { CompareView } from "@/features/marketplace/marketplace";

export default function Page() {
  return <><PageHeader title="مقایسه کالاها" /><CompareView base="/mechanic/marketplace" /></>;
}
