import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/seo";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [{ userAgent: "*", allow: "/", disallow: ["/customer/", "/mechanic/", "/supplier/", "/admin/", "/bff/", "/api/", "/login", "/register", "/forgot-password", "/payment/", "/shared/"] }],
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
