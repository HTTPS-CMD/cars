import type { Metadata } from "next";

import { JsonLd } from "@/components/shared/json-ld";
import { WorkshopDetail } from "@/features/workshops/workshop-detail";
import { abs, serverGet } from "@/lib/seo";

export const revalidate = 300;
type Params = { params: Promise<{ slug: string }> };

const load = (slug: string) => serverGet<any>(`/workshops/${encodeURIComponent(slug)}/`);

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const slug = decodeURIComponent((await params).slug);
  const w = await load(slug);
  if (!w) return { title: "تعمیرگاه", robots: { index: false } };
  const title = `${w.name} — ${w.type_display} در ${w.city}`;
  const description = (w.description || `${w.name}، ${w.type_display} در ${w.city}. مشاهده خدمات، قیمت، امتیاز مشتریان و ثبت نوبت آنلاین.`).slice(0, 160);
  const images = w.logo || w.cover ? [{ url: abs(w.logo || w.cover) }] : undefined;
  return { title, description, alternates: { canonical: `/workshops/${encodeURIComponent(slug)}` }, openGraph: { title, description, type: "website", images }, twitter: { card: "summary", title, description } };
}

export default async function Page({ params }: Params) {
  const slug = decodeURIComponent((await params).slug);
  const [w, reviews] = await Promise.all([load(slug), serverGet<any>(`/workshops/${encodeURIComponent(slug)}/reviews/`)]);
  const b = w?.branches?.[0];
  const ld = w && {
    "@context": "https://schema.org", "@type": "AutoRepair", name: w.name, url: abs(`/workshops/${encodeURIComponent(slug)}`), description: w.description || undefined,
    image: w.logo ? abs(w.logo) : undefined, telephone: w.phone || undefined, address: { "@type": "PostalAddress", addressLocality: w.city, streetAddress: w.address || b?.address || undefined, addressCountry: "IR" },
    geo: w.lat && w.lng ? { "@type": "GeoCoordinates", latitude: w.lat, longitude: w.lng } : undefined,
    aggregateRating: w.rating_count > 0 ? { "@type": "AggregateRating", ratingValue: Number(w.rating_avg), reviewCount: w.rating_count } : undefined,
  };
  return (
    <div className="container py-8">
      {ld && <JsonLd data={ld} />}
      <WorkshopDetail slug={slug} initial={w} initialReviews={reviews} />
    </div>
  );
}
