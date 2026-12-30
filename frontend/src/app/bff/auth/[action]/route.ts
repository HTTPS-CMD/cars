import { NextRequest, NextResponse } from "next/server";

import { BACKEND_API, MAX_BODY_BYTES, REFRESH_COOKIE, clearSessionCookies, forwardHeaders, isSameOrigin, setSessionCookies } from "@/lib/server/session";

export const dynamic = "force-dynamic";

/** Credential endpoints: the backend returns {access, refresh, user}; the refresh token is moved into an httpOnly cookie. */
const LOGIN_ENDPOINTS: Record<string, string> = {
  login: "/auth/login/", "login-otp": "/auth/login/otp/", register: "/auth/register/",
  // Staff two-factor steps. The first factor alone returns only a short-lived `mfa_token`, never real tokens.
  "mfa-verify": "/auth/mfa/verify/", "mfa-setup": "/auth/mfa/setup/", "mfa-confirm": "/auth/mfa/confirm/",
};

type Tokens = { access: string; refresh: string };

/*
 * Refresh tokens rotate and are single-use. When several tabs refresh at once they must all receive the same result,
 * otherwise the second request presents an already-blacklisted token and the user is logged out.
 */
const g = globalThis as unknown as { __inflight?: Map<string, Promise<Tokens | null>>; __recent?: Map<string, { tokens: Tokens; until: number }> };
const inflight = (g.__inflight ??= new Map());
const recent = (g.__recent ??= new Map());
const GRACE_MS = 20_000;

async function rotate(req: NextRequest, refresh: string): Promise<Tokens | null> {
  const now = Date.now();
  for (const [k, v] of recent) if (v.until < now) recent.delete(k);
  const hit = recent.get(refresh);
  if (hit) return hit.tokens;
  let p = inflight.get(refresh);
  if (!p) {
    p = (async () => {
      try {
        const r = await fetch(`${BACKEND_API}/auth/token/refresh/`, { method: "POST", headers: forwardHeaders(req), body: JSON.stringify({ refresh }), cache: "no-store" });
        if (!r.ok) return null;
        const data = await r.json();
        if (!data?.access || !data?.refresh) return null;
        const tokens = { access: data.access as string, refresh: data.refresh as string };
        recent.set(refresh, { tokens, until: Date.now() + GRACE_MS });
        return tokens;
      } catch {
        return null;
      } finally {
        inflight.delete(refresh);
      }
    })();
    inflight.set(refresh, p);
  }
  return p;
}

const json = (body: unknown, status = 200) => NextResponse.json(body, { status, headers: { "Cache-Control": "no-store" } });
const apiError = (message: string, status: number, code = "error") => json({ error: { code, message, details: null } }, status);

export async function POST(req: NextRequest, { params }: { params: Promise<{ action: string }> }) {
  const { action } = await params;
  if (!isSameOrigin(req)) return apiError("درخواست نامعتبر است.", 403, "forbidden_origin");

  if (action in LOGIN_ENDPOINTS) {
    const raw = await req.text();
    if (raw.length > MAX_BODY_BYTES) return apiError("درخواست بیش از حد بزرگ است.", 413, "payload_too_large");
    let r: Response;
    try {
      r = await fetch(`${BACKEND_API}${LOGIN_ENDPOINTS[action]}`, { method: "POST", headers: forwardHeaders(req), body: raw, cache: "no-store" });
    } catch {
      return apiError("ارتباط با سرور برقرار نشد.", 502, "bad_gateway");
    }
    const data = await r.json().catch(() => null);
    if (!r.ok) return json(data ?? { error: { code: "error", message: "خطای ناشناخته رخ داد.", details: null } }, r.status || 502);
    // A success without tokens is a second-factor challenge / enrolment payload: pass it through, set no cookies.
    if (!data?.access || !data?.refresh) return json(data ?? {});
    const res = json({ access: data.access, user: data.user, ...(data.recovery_codes ? { recovery_codes: data.recovery_codes } : {}) }, r.status);
    setSessionCookies(req, res, data.refresh);
    return res;
  }

  if (action === "refresh") {
    const refresh = req.cookies.get(REFRESH_COOKIE)?.value;
    const tokens = refresh ? await rotate(req, refresh) : null;
    if (!tokens) {
      const res = apiError("نشست شما منقضی شده است. دوباره وارد شوید.", 401, "token_not_valid");
      clearSessionCookies(res);
      return res;
    }
    // Return the profile together with the token: the browser then needs no separate /auth/me round trip before it can render.
    const me = await fetch(`${BACKEND_API}/auth/me/`, { headers: { ...forwardHeaders(req), Authorization: `Bearer ${tokens.access}` }, cache: "no-store", signal: AbortSignal.timeout(4000) })
      .then((m) => (m.ok ? m.json() : null)).catch(() => null);
    const res = json({ access: tokens.access, ...(me ? { user: me } : {}) });
    setSessionCookies(req, res, tokens.refresh);
    return res;
  }

  if (action === "logout") {
    const refresh = req.cookies.get(REFRESH_COOKIE)?.value;
    if (refresh) {
      // Blacklist server-side so a copied refresh token is useless. Best effort: the cookie is cleared regardless.
      await fetch(`${BACKEND_API}/auth/logout/`, { method: "POST", headers: forwardHeaders(req), body: JSON.stringify({ refresh }), cache: "no-store" }).catch(() => undefined);
    }
    const res = json({ detail: "با موفقیت خارج شدید." });
    clearSessionCookies(res);
    return res;
  }

  return apiError("مسیر نامعتبر است.", 404, "not_found");
}
