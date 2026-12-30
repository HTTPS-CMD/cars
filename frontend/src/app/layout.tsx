import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";

import "@/styles/globals.css";

import { JsonLd } from "@/components/shared/json-ld";
import { SITE_DESCRIPTION, SITE_NAME, SITE_URL, brandCss, serverGet } from "@/lib/seo";
import { THEME_SCRIPT } from "@/lib/theme";

import { Providers } from "./providers";

const vazir = localFont({ src: "../fonts/Vazirmatn-Variable.woff2", variable: "--font-vazir", display: "swap", weight: "100 900" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: "CARS | پلتفرم هوشمند خدمات خودرو و بازار قطعات", template: "%s | CARS" },
  description: SITE_DESCRIPTION,
  applicationName: SITE_NAME,
  alternates: { canonical: "./" },
  openGraph: { type: "website", locale: "fa_IR", siteName: SITE_NAME, title: "CARS | پلتفرم هوشمند خدمات خودرو و بازار قطعات", description: SITE_DESCRIPTION },
  twitter: { card: "summary", title: "CARS | پلتفرم هوشمند خدمات خودرو و بازار قطعات", description: SITE_DESCRIPTION },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: [
  { media: "(prefers-color-scheme: light)", color: "#1D4ED8" },
  { media: "(prefers-color-scheme: dark)", color: "#0A0F1C" },
] };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Admin-configurable brand colour (Settings → Branding). Cached 60s; falls back to the stylesheet defaults if the API is down.
  const meta = await serverGet<{ brand_primary_color?: string }>("/meta/", { revalidate: 60, tags: ["meta"] });
  const brand = brandCss(meta?.brand_primary_color);
  return (
    // suppressHydrationWarning: THEME_SCRIPT adds the "dark" class before React hydrates.
    <html lang="fa" dir="rtl" className={vazir.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        {brand && <style dangerouslySetInnerHTML={{ __html: brand }} />}
      </head>
      <body className="min-h-screen font-sans" suppressHydrationWarning>
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:right-4 focus:top-4 focus:z-[100] focus:rounded-lg focus:bg-card focus:px-4 focus:py-2 focus:shadow-lift">
          پرش به محتوای اصلی
        </a>
        <JsonLd data={[
          { "@context": "https://schema.org", "@type": "Organization", name: SITE_NAME, url: SITE_URL, logo: `${SITE_URL}/icon.svg`, description: SITE_DESCRIPTION },
          { "@context": "https://schema.org", "@type": "WebSite", name: SITE_NAME, url: SITE_URL, inLanguage: "fa-IR", potentialAction: { "@type": "SearchAction", target: `${SITE_URL}/search?q={search_term_string}`, "query-input": "required name=search_term_string" } },
        ]} />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
