import type { MetadataRoute } from "next";

import { SITE_URL, serverGet } from "@/lib/seo";

export const revalidate = 3600;

const STATIC: [string, number][] = [["/", 1], ["/workshops", 0.9], ["/marketplace", 0.9], ["/suppliers", 0.8], ["/mechanics", 0.7], ["/services", 0.8], ["/how-it-works", 0.6], ["/pricing", 0.6], ["/faq", 0.6], ["/about", 0.4], ["/contact", 0.4], ["/terms", 0.2], ["/privacy", 0.2]];

const rows = (d: any): any[] => (Array.isArray(d) ? d : d?.results ?? []);

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [w, p, s] = await Promise.all([
    serverGet("/workshops/", { params: { page_size: 500 }, revalidate: 3600 }),
    serverGet("/products/", { params: { page_size: 500 }, revalidate: 3600 }),
    serverGet("/suppliers/", { params: { page_size: 500 }, revalidate: 3600 }),
  ]);
  const now = new Date();
  return [
    ...STATIC.map(([path, priority]) => ({ url: `${SITE_URL}${path}`, lastModified: now, changeFrequency: "weekly" as const, priority })),
    ...rows(w).filter((x) => x.slug).map((x) => ({ url: `${SITE_URL}/workshops/${encodeURIComponent(x.slug)}`, lastModified: now, changeFrequency: "weekly" as const, priority: 0.7 })),
    ...rows(p).filter((x) => x.id).map((x) => ({ url: `${SITE_URL}/marketplace/${x.id}`, lastModified: now, changeFrequency: "weekly" as const, priority: 0.6 })),
    ...rows(s).filter((x) => x.slug).map((x) => ({ url: `${SITE_URL}/suppliers/${encodeURIComponent(x.slug)}`, lastModified: now, changeFrequency: "weekly" as const, priority: 0.6 })),
  ];
}
