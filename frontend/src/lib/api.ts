"use client";

import { useAuth } from "@/stores/auth";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api/v1";

export class ApiError extends Error {
  status: number;
  code: string;
  details: any;
  constructor(status: number, message: string, code = "error", details: any = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
  /** First validation message per field, for forms. */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (this.details && typeof this.details === "object" && !Array.isArray(this.details)) {
      for (const [k, v] of Object.entries(this.details)) out[k] = Array.isArray(v) ? String(v[0]) : typeof v === "object" ? JSON.stringify(v) : String(v);
    }
    return out;
  }
}

let refreshing: Promise<boolean> | null = null;

/** Gets a fresh access token using the httpOnly refresh cookie (via the same-origin BFF). Concurrent callers share one request. */
export async function refreshToken(): Promise<boolean> {
  if (!refreshing) {
    refreshing = fetch("/bff/auth/refresh", { method: "POST", headers: { Accept: "application/json" }, cache: "no-store" })
      .then(async (r) => {
        if (!r.ok) {
          useAuth.getState().clear();
          return false;
        }
        const data = await r.json();
        useAuth.getState().setTokens(data.access);
        if (data.user) useAuth.getState().setUser(data.user);
        return true;
      })
      .catch(() => false)
      .finally(() => {
        setTimeout(() => (refreshing = null), 0);
      });
  }
  return refreshing;
}

let booting: Promise<void> | null = null;

/** Restores the session on page load: if the (non-secret) session flag cookie exists, exchange the refresh cookie for an access token. */
export function bootstrapSession(): Promise<void> {
  if (!booting) {
    booting = (async () => {
      try {
        try { localStorage.removeItem("cars-auth"); } catch { /* legacy token storage from before the httpOnly-cookie migration */ }
        if (typeof document !== "undefined" && document.cookie.split("; ").includes("cars_session=1") && (await refreshToken())) {
          if (!useAuth.getState().user) useAuth.getState().setUser(await api<any>("/auth/me/"));
        }
      } catch {
        useAuth.getState().clear();
      } finally {
        useAuth.setState({ hydrated: true });
      }
    })();
  }
  return booting;
}

type Options = { method?: string; body?: any; params?: Record<string, any>; raw?: boolean; auth?: boolean; bff?: boolean };

export async function api<T = any>(path: string, opts: Options = {}, retry = true): Promise<T> {
  const { method = "GET", body, params, raw = false, auth = true, bff = false } = opts;
  let url = bff || path.startsWith("http") ? path : `${API_BASE}${path}`;
  if (params) {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && v !== null && v !== "" && sp.set(k, String(v)));
    if ([...sp].length) url += (url.includes("?") ? "&" : "?") + sp.toString();
  }
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = useAuth.getState().access;
  if (auth && token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(url, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "ارتباط با سرور برقرار نشد. اتصال اینترنت را بررسی کنید.", "network");
  }
  if (res.status === 401 && auth && token && retry && (await refreshToken())) {
    return api<T>(path, opts, false);
  }
  if (raw) {
    if (!res.ok) throw new ApiError(res.status, "دریافت فایل ناموفق بود.");
    return res as unknown as T;
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = data?.error;
    throw new ApiError(res.status, err?.message || "خطای ناشناخته رخ داد.", err?.code, err?.details);
  }
  return data as T;
}

/** Credential calls go through the BFF so the refresh token is stored as an httpOnly cookie, never exposed to JavaScript. */
export const bff = <T = any>(action: "login" | "login-otp" | "register" | "logout" | "mfa-verify" | "mfa-setup" | "mfa-confirm", body?: any) =>
  api<T>(`/bff/auth/${action}`, { method: "POST", body: body ?? {}, auth: false, bff: true });

export const get = <T = any>(path: string, params?: Record<string, any>) => api<T>(path, { params });
export const post = <T = any>(path: string, body?: any) => api<T>(path, { method: "POST", body });
export const patch = <T = any>(path: string, body?: any) => api<T>(path, { method: "PATCH", body });
export const put = <T = any>(path: string, body?: any) => api<T>(path, { method: "PUT", body });
export const del = <T = any>(path: string, params?: Record<string, any>) => api<T>(path, { method: "DELETE", params });

export async function download(path: string, filename: string) {
  const res = await api<Response>(path, { raw: true });
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function toFormData(data: Record<string, any>): FormData {
  const fd = new FormData();
  Object.entries(data).forEach(([k, v]) => {
    if (v === undefined || v === null) return;
    if (Array.isArray(v)) v.forEach((x) => fd.append(k, x));
    else fd.append(k, v instanceof Blob ? v : String(v));
  });
  return fd;
}
