"use client";

import { create } from "zustand";

import type { Role, User } from "@/types";

/**
 * Session state lives in memory only. The access token is short-lived; the refresh token is an httpOnly cookie that
 * JavaScript cannot read (see src/app/bff/auth), so an XSS bug cannot exfiltrate a long-lived credential.
 */
interface AuthState {
  access: string | null;
  user: User | null;
  /** true once the initial session restore (cookie refresh) has finished, successfully or not */
  hydrated: boolean;
  setSession: (s: { access: string; user: User }) => void;
  setTokens: (access: string) => void;
  setUser: (u: User) => void;
  clear: () => void;
  hasRole: (...roles: Role[]) => boolean;
}

export const useAuth = create<AuthState>()((set, get) => ({
  access: null,
  user: null,
  hydrated: false,
  setSession: ({ access, user }) => set({ access, user }),
  setTokens: (access) => set({ access }),
  setUser: (user) => set({ user }),
  clear: () => set({ access: null, user: null }),
  hasRole: (...roles) => !!get().user?.roles?.some((r) => roles.includes(r)),
}));

export const PANEL_HOME: Record<string, string> = {
  admin: "/admin",
  support: "/admin",
  supplier: "/supplier",
  supplier_staff: "/supplier",
  workshop_owner: "/mechanic",
  mechanic: "/mechanic",
  workshop_staff: "/mechanic",
  customer: "/customer",
};

export function homeFor(user: User | null): string {
  if (!user) return "/login";
  for (const r of ["admin", "support", "supplier", "supplier_staff", "workshop_owner", "mechanic", "workshop_staff", "customer"] as Role[]) {
    if (user.roles.includes(r)) return PANEL_HOME[r];
  }
  return "/customer";
}
