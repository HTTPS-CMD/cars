import type { Metadata } from "next";

import { JsonLd } from "@/components/shared/json-ld";
import { abs, serverGet } from "@/lib/seo";

import { SupplierDetail } from "./supplier-detail";

export const revalidate = 300;
type Params = { params: Promise<{ slug: string }> };

const load = (slug: string) => serverGet<any>(`/suppliers/${encodeURIComponent(slug)}/`);

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const slug = decodeURIComponent((await params).slug);
  const s = await load(slug);
  if (!s) return { title: "تأمین‌کننده", robots: { index: false } };
  const title = `${s.company_name} — ${s.business_type_display} در ${s.city}`;
  const description = (s.description || `${s.company_name}، ${s.business_type_display} قطعات یدکی در ${s.city}. مشاهده کالاها و قیمت عمده.`).slice(0, 160);
  return { title, description, alternates: { canonical: `/suppliers/${encodeURIComponent(slug)}` }, openGraph: { title, description, type: "website", images: s.logo ? [{ url: abs(s.logo) }] : undefined } };
}

export default async function Page({ params }: Params) {
  const slug = decodeURIComponent((await params).slug);
  const s = await load(slug);
  const products = s ? await serverGet<any>("/products/", { params: { supplier: s.id } }) : null;
  const ld = s && {
    "@context": "https://schema.org", "@type": "Organization", name: s.company_name, url: abs(`/suppliers/${encodeURIComponent(slug)}`), logo: s.logo ? abs(s.logo) : undefined,
    description: s.description || undefined, address: { "@type": "PostalAddress", addressLocality: s.city, addressCountry: "IR" },
    aggregateRating: s.rating_count > 0 ? { "@type": "AggregateRating", ratingValue: Number(s.rating_avg), reviewCount: s.rating_count } : undefined,
  };
  return (<>{ld && <JsonLd data={ld} />}<SupplierDetail slug={slug} initial={s} initialProducts={products} /></>);
}
