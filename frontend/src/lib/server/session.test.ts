// @vitest-environment node
import { NextRequest, NextResponse } from "next/server";
import { describe, expect, it } from "vitest";

import { COOKIE_PATH, REFRESH_COOKIE, SESSION_FLAG, clearSessionCookies, forwardHeaders, isSameOrigin, isSecureRequest, setSessionCookies } from "./session";

const req = (headers: Record<string, string>, url = "http://localhost:3000/bff/auth/login") => new NextRequest(url, { method: "POST", headers });

describe("isSameOrigin (CSRF defence for cookie-authenticated endpoints)", () => {
  it("accepts a same-origin browser request", () => {
    expect(isSameOrigin(req({ origin: "http://localhost:3000", host: "localhost:3000" }))).toBe(true);
  });
  it("rejects a foreign Origin", () => {
    expect(isSameOrigin(req({ origin: "https://evil.example", host: "localhost:3000" }))).toBe(false);
  });
  it("rejects requests without an Origin header (non-browser or stripped)", () => {
    expect(isSameOrigin(req({ host: "localhost:3000" }))).toBe(false);
  });
  it("rejects when the browser says the request is cross-site, even if Origin matches", () => {
    expect(isSameOrigin(req({ origin: "http://localhost:3000", host: "localhost:3000", "sec-fetch-site": "cross-site" }))).toBe(false);
  });
  it("uses the forwarded host behind a reverse proxy", () => {
    expect(isSameOrigin(req({ origin: "https://cars.example", host: "frontend:3000", "x-forwarded-host": "cars.example" }))).toBe(true);
  });
  it("rejects a malformed Origin", () => {
    expect(isSameOrigin(req({ origin: "not a url", host: "localhost:3000" }))).toBe(false);
  });
});

describe("session cookies", () => {
  it("stores the refresh token httpOnly, strict and scoped to the auth path; the flag cookie holds no secret", () => {
    const res = NextResponse.json({});
    setSessionCookies(req({ "x-forwarded-proto": "https" }), res, "REFRESH.TOKEN.VALUE");
    const refresh = res.cookies.get(REFRESH_COOKIE)!;
    expect(refresh.value).toBe("REFRESH.TOKEN.VALUE");
    expect(refresh).toMatchObject({ httpOnly: true, secure: true, sameSite: "strict", path: COOKIE_PATH });
    const flag = res.cookies.get(SESSION_FLAG)!;
    expect(flag.value).toBe("1");
    expect(flag.httpOnly).toBeFalsy();
  });
  it("is not marked Secure over plain HTTP (local development)", () => {
    const res = NextResponse.json({});
    setSessionCookies(req({}), res, "x");
    expect(res.cookies.get(REFRESH_COOKIE)!.secure).toBe(false);
    expect(isSecureRequest(req({ "x-forwarded-proto": "https" }))).toBe(true);
  });
  it("clears both cookies", () => {
    const res = NextResponse.json({});
    clearSessionCookies(res);
    expect(res.cookies.get(REFRESH_COOKIE)!.value).toBe("");
    expect(res.cookies.get(SESSION_FLAG)!.value).toBe("");
  });
});

describe("forwardHeaders", () => {
  it("passes the proxy-set client address through unchanged and never forwards cookies or Authorization", () => {
    const h = forwardHeaders(req({ "x-forwarded-for": "203.0.113.9", cookie: "cars_refresh=secret", authorization: "Bearer x", "user-agent": "UA" }));
    expect(h["X-Forwarded-For"]).toBe("203.0.113.9");
    expect(h["User-Agent"]).toBe("UA");
    expect(JSON.stringify(h)).not.toMatch(/secret|Bearer/);
  });
});
