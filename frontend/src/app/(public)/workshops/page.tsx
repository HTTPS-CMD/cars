import { Suspense } from "react";

import { PublicHero } from "@/features/common/public-content";
import { WorkshopSearch } from "@/features/workshops/workshop-search";
import { serverGet } from "@/lib/seo";

export const metadata = { title: "یافتن تعمیرگاه", description: "تعمیرگاه‌های تأییدشده را بر اساس فاصله، امتیاز، قیمت و تخصص پیدا کنید و آنلاین نوبت بگیرید." };

/** Unfiltered first view is rendered on the server (data cached 5 min); filtered URLs are fetched by the client. */
export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[]>> }) {
  const unfiltered = Object.keys(await searchParams).length === 0;
  const [list, cats, brands] = unfiltered ? await Promise.all([serverGet("/workshops/"), serverGet<any[]>("/services/categories/"), serverGet<any[]>("/vehicles/brands/", { revalidate: 3600 })]) : [null, null, null];
  return (
    <>
      <PublicHero title="یافتن تعمیرگاه و مرکز خدمات" subtitle="تعمیرگاه‌های تأییدشده را بر اساس فاصله، امتیاز، قیمت و تخصص پیدا کنید و آنلاین نوبت بگیرید." />
      <div className="container py-8"><Suspense><WorkshopSearch detailBase="/workshops" initial={unfiltered ? { list, cats: cats ?? undefined, brands: brands ?? undefined } : undefined} /></Suspense></div>
    </>
  );
}
