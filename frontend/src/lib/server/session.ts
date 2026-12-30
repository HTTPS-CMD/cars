import type { NextRequest, NextResponse } from "next/server";

/** Server-only helpers for the auth BFF (Route Handlers under /bff/auth). The refresh token never reaches browser JavaScript. */

export const BACKEND_API = `${(process.env.BACKEND_INTERNAL_URL || "http://localhost:8000").replace(/\/$/, "")}/api/v1`;
export const REFRESH_COOKIE = "cars_refresh";
/** Non-secret marker so the client knows whether a refresh is worth attempting (it cannot see httpOnly cookies). */
export const SESSION_FLAG = "cars_session";
export const COOKIE_PATH = "/bff/auth";
const MAX_AGE = 60 * 60 * 24 * Number(process.env.REFRESH_COOKIE_DAYS || 14); // keep in sync with JWT_REFRESH_DAYS on the backend
export const MAX_BODY_BYTES = 16 * 1024;

export function isSecureRequest(req: NextRequest): boolean {
  const proto = (req.headers.get("x-forwarded-proto") || req.nextUrl.protocol.replace(":", "")).split(",")[0].trim();
  return proto === "https";
}

/**
 * CSRF defence for cookie-authenticated endpoints: only same-origin browser requests are accepted.
 * `Origin` must match the host the request was addressed to; `Sec-Fetch-Site`, when present, must not say cross-site.
 */
export function isSameOrigin(req: NextRequest): boolean {
  const site = req.headers.get("sec-fetch-site");
  if (site && !["same-origin", "none"].includes(site)) return false;
  const origin = req.headers.get("origin");
  if (!origin) return false;
  const host = (req.headers.get("x-forwarded-host") || req.headers.get("host") || "").split(",")[0].trim();
  try {
    return new URL(origin).host === host;
  } catch {
    return false;
  }
}

/** Headers for the backend call. X-Forwarded-For is passed through untouched: the proxy in front sets it and the backend trusts exactly that many hops. */
export function forwardHeaders(req: NextRequest, extra: Record<string, string> = {}): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json", Accept: "application/json", ...extra };
  const xff = req.headers.get("x-forwarded-for");
  if (xff) h["X-Forwarded-For"] = xff;
  const ua = req.headers.get("user-agent");
  if (ua) h["User-Agent"] = ua;
  return h;
}

export function setSessionCookies(req: NextRequest, res: NextResponse, refresh: string) {
  const secure = isSecureRequest(req);
  res.cookies.set(REFRESH_COOKIE, refresh, { httpOnly: true, secure, sameSite: "strict", path: COOKIE_PATH, maxAge: MAX_AGE });
  res.cookies.set(SESSION_FLAG, "1", { httpOnly: false, secure, sameSite: "lax", path: "/", maxAge: MAX_AGE });
}

export function clearSessionCookies(res: NextResponse) {
  res.cookies.set(REFRESH_COOKIE, "", { httpOnly: true, path: COOKIE_PATH, maxAge: 0 });
  res.cookies.set(SESSION_FLAG, "", { path: "/", maxAge: 0 });
}
