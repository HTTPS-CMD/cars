import type { Metadata } from "next";

import { JsonLd } from "@/components/shared/json-ld";
import { ProductDetail } from "@/features/marketplace/marketplace";
import { abs, serverGet } from "@/lib/seo";

export const revalidate = 300;
type Params = { params: Promise<{ id: string }> };

const load = (id: string) => serverGet<any>(`/products/${encodeURIComponent(id)}/`);

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { id } = await params;
  const p = await load(id);
  if (!p) return { title: "قطعه یدکی", robots: { index: false } };
  const title = `${p.name}${p.brand_name ? ` — ${p.brand_name}` : ""}`;
  const description = (p.description || `خرید عمده ${p.name}${p.brand_name ? ` برند ${p.brand_name}` : ""} از ${p.supplier_name} (${p.supplier_city}) با قیمت پلکانی و موجودی لحظه‌ای.`).slice(0, 160);
  const img = p.images?.[0]?.image || p.image;
  return { title, description, alternates: { canonical: `/marketplace/${id}` }, openGraph: { title, description, type: "website", images: img ? [{ url: abs(img) }] : undefined }, twitter: { card: "summary", title, description } };
}

export default async function Page({ params }: Params) {
  const { id } = await params;
  const [p, alternatives] = await Promise.all([load(id), serverGet<any[]>(`/products/${encodeURIComponent(id)}/alternatives/`)]);
  const price = Number(p?.price?.unit_price);
  const ld = p && {
    "@context": "https://schema.org", "@type": "Product", name: p.name, sku: p.sku || undefined, mpn: p.manufacturer_part_number || undefined,
    brand: p.brand_name ? { "@type": "Brand", name: p.brand_name } : undefined, category: p.category_name, description: p.description || undefined,
    image: (p.images?.length ? p.images.map((i: any) => abs(i.image)) : p.image ? [abs(p.image)] : undefined),
    aggregateRating: p.rating_count > 0 ? { "@type": "AggregateRating", ratingValue: Number(p.rating_avg), reviewCount: p.rating_count } : undefined,
    offers: Number.isFinite(price) && price > 0 ? { "@type": "Offer", priceCurrency: "IRT", price, itemCondition: p.condition === "new" ? "https://schema.org/NewCondition" : undefined, seller: { "@type": "Organization", name: p.supplier_name }, url: abs(`/marketplace/${id}`) } : undefined,
  };
  return (
    <div className="container py-8">
      {ld && <JsonLd data={ld} />}
      <ProductDetail id={id} base="/marketplace" initial={p} initialAlternatives={alternatives ?? undefined} />
    </div>
  );
}
