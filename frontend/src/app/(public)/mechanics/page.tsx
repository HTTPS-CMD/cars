import { Suspense } from "react";

import { PublicHero } from "@/features/common/public-content";
import { WorkshopSearch } from "@/features/workshops/workshop-search";

export const metadata = { title: "یافتن مکانیک" };

export default function Page() {
  return (
    <>
      <PublicHero title="یافتن مکانیک متخصص" subtitle="مکانیک‌های عمومی، برق‌کار، متخصص گیربکس و عیب‌یابی را مقایسه کنید." />
      <div className="container py-8"><Suspense><WorkshopSearch detailBase="/workshops" presetTypes="general,electric,transmission,diagnostic,service_center" /></Suspense></div>
    </>
  );
}
