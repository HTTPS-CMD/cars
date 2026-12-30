/** Shared SEO helpers (usable from server components and route handlers). */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || process.env.FRONTEND_URL || "http://localhost:3000").replace(/\/$/, "");
export const SITE_NAME = "CARS";
export const SITE_DESCRIPTION = "نوبت‌دهی تعمیرگاه، سوابق دیجیتال سرویس خودرو، یادآور سرویس دوره‌ای و بازار عمده قطعات یدکی در یک پلتفرم.";

const BACKEND_API = `${process.env.BACKEND_INTERNAL_URL || "http://localhost:8000"}/api/v1`;

/**
 * Server-side GET against the Django API for public pages. Cached (ISR) for `revalidate` seconds. Returns null on any failure so
 * the page still renders and the client component falls back to fetching on its own.
 */
export async function serverGet<T = any>(path: string, opts: { params?: Record<string, string | number>; revalidate?: number; tags?: string[] } = {}): Promise<T | null> {
  const qs = opts.params ? "?" + new URLSearchParams(Object.entries(opts.params).map(([k, v]) => [k, String(v)])).toString() : "";
  try {
    const r = await fetch(`${BACKEND_API}${path}${qs}`, { headers: { Accept: "application/json" }, next: { revalidate: opts.revalidate ?? 300, tags: ["api", ...(opts.tags ?? [])] }, signal: AbortSignal.timeout(4000) });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

export const abs = (path: string) => (path.startsWith("http") ? path : `${SITE_URL}${path.startsWith("/") ? "" : "/"}${path}`);

/** Serialises JSON-LD safely for a <script> tag (escapes "<" so data can never close the tag). */
export const jsonLd = (data: unknown) => JSON.stringify(data).replace(/</g, "\\u003c");

export const NOINDEX = { robots: { index: false, follow: false } } as const;

export { brandCss } from "./brand";
