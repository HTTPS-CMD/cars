import { Suspense } from "react";

import { PublicHero } from "@/features/common/public-content";
import { Marketplace } from "@/features/marketplace/marketplace";
import { serverGet } from "@/lib/seo";

export const metadata = { title: "بازار قطعات یدکی", description: "بازار عمده قطعات یدکی با قیمت پلکانی، موجودی لحظه‌ای و بررسی سازگاری با خودرو از تأمین‌کنندگان تأییدشده." };

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[]>> }) {
  const unfiltered = Object.keys(await searchParams).length === 0;
  const [list, cats, brands, vbrands] = unfiltered
    ? await Promise.all([serverGet("/products/"), serverGet<any[]>("/products/categories/", { revalidate: 600 }), serverGet<any[]>("/products/brands/", { revalidate: 600 }), serverGet<any[]>("/vehicles/brands/", { revalidate: 3600 })])
    : [null, null, null, null];
  return (
    <>
      <PublicHero title="بازار عمده قطعات یدکی" subtitle="قیمت پلکانی، موجودی لحظه‌ای و سازگاری دقیق با خودرو؛ مستقیم از تأمین‌کنندگان تأییدشده." />
      <div className="container py-8"><Suspense><Marketplace base="/marketplace" initial={unfiltered ? { list, cats: cats ?? undefined, brands: brands ?? undefined, vbrands: vbrands ?? undefined } : undefined} /></Suspense></div>
    </>
  );
}
