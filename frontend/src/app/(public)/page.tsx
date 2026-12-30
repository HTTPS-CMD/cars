import { HomeView } from "./home-view";
import { JsonLd } from "@/components/shared/json-ld";
import { FAQ_ITEMS } from "@/features/common/public-content";
import { serverGet } from "@/lib/seo";

export const revalidate = 300;

/** Rendered on the server (ISR) so crawlers and first paint get real content instead of an empty shell. */
export default async function HomePage() {
  const [stats, cats, workshops, suppliers, products, reviews] = await Promise.all([
    serverGet("/meta/stats/"),
    serverGet("/services/categories/"),
    serverGet("/workshops/", { params: { ordering: "rating", page_size: 4 } }),
    serverGet("/suppliers/", { params: { page_size: 4 } }),
    serverGet("/products/", { params: { ordering: "popular", page_size: 8 } }),
    serverGet("/meta/featured-reviews/"),
  ]);
  return (
    <>
      <JsonLd data={{ "@context": "https://schema.org", "@type": "FAQPage", mainEntity: FAQ_ITEMS.slice(0, 5).map(([q, a]) => ({ "@type": "Question", name: q, acceptedAnswer: { "@type": "Answer", text: a } })) }} />
      <HomeView initial={{ stats, cats, workshops, suppliers, products, reviews }} />
    </>
  );
}
