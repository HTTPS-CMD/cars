import path from "node:path";
import { fileURLToPath } from "node:url";

const BACKEND = process.env.BACKEND_INTERNAL_URL || "http://localhost:8000";
const isDev = process.env.NODE_ENV !== "production";

/** Origins the browser may talk to besides this site (only when the API/WebSocket are on a different host). */
const extraOrigins = [process.env.NEXT_PUBLIC_API_URL, process.env.NEXT_PUBLIC_WS_URL]
  .filter(Boolean)
  .map((u) => { try { return new URL(u).origin; } catch { return null; } })
  .filter(Boolean);

/**
 * Content-Security-Policy. `connect-src` is the important one: even if script were injected, it could only talk to this
 * site, so stolen data could not be sent to an attacker's server. Next.js needs inline bootstrap scripts, hence
 * 'unsafe-inline' for script-src (a nonce-based policy would force fully dynamic rendering of every page).
 */
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self' ${extraOrigins.join(" ")} ${isDev ? "ws: wss:" : ""}`.trim(),
  "frame-src https://www.openstreetmap.org",
  "frame-ancestors 'none'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  ...(isDev ? [] : ["upgrade-insecure-requests"]),
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  outputFileTracingRoot: path.dirname(fileURLToPath(import.meta.url)), // ignore stray lockfiles in parent folders
  reactStrictMode: true,
  skipTrailingSlashRedirect: true, // keep the trailing slash on proxied Django API URLs
  poweredByHeader: false,
  eslint: { ignoreDuringBuilds: false },
  images: { unoptimized: true },
  async rewrites() {
    // Same-origin API access in development; Nginx performs the same routing in Docker.
    return [
      { source: "/api/:path*", destination: `${BACKEND}/api/:path*/` },
      { source: "/media/:path*", destination: `${BACKEND}/media/:path*` },
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "Content-Security-Policy", value: csp },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self), payment=()" },
          // HSTS is sent only in production; enable it once the site is served exclusively over HTTPS.
          ...(!isDev && process.env.ENABLE_HSTS === "true" ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }] : []),
        ],
      },
    ];
  },
};

export default nextConfig;
