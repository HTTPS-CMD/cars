"use client";

import { Bell, ChevronDown, LogOut, Menu, Search, User as UserIcon, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { Logo } from "@/components/shared/logo";
import { LoadingBlock } from "@/components/shared/page";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown";
import { useApi } from "@/hooks/use-api";
import { api, bff, post } from "@/lib/api";
import { formatNumber, relativeTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { homeFor, useAuth } from "@/stores/auth";
import type { User } from "@/types";

import { PANELS } from "./nav";

function NotificationBell({ panel }: { panel: string }) {
  const { data, refetch } = useApi<{ count: number; latest: any[] }>("/notifications/unread-count/", undefined, { refetchInterval: (q) => (q.state.status === "error" ? 120_000 : 30_000) });
  const seen = useRef<number | null>(null);
  const access = useAuth((s) => s.access);

  // Realtime channel (best effort) + browser notifications for new items.
  useEffect(() => {
    if (!access || typeof window === "undefined") return;
    let ws: WebSocket | null = null;
    let cancelled = false;
    try {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const host = process.env.NEXT_PUBLIC_WS_URL || `${proto}://${window.location.host}`;
      // A single-use, 30-second ticket authenticates the socket, so the JWT never appears in the URL.
      post("/auth/ws-ticket/").then(({ ticket }) => {
        if (cancelled) return;
        ws = new WebSocket(`${host}/ws/notifications/?ticket=${ticket}`);
        ws.onmessage = (ev) => {
          const msg = JSON.parse(ev.data);
          if (msg.event === "notification") {
            refetch();
            if ("Notification" in window && Notification.permission === "granted") new Notification(msg.data.title, { body: msg.data.body, dir: "rtl", lang: "fa" });
          }
        };
        ws.onerror = () => ws?.close();
      }).catch(() => undefined);
    } catch {
      /* polling remains active */
    }
    return () => { cancelled = true; ws?.close(); };
  }, [access, refetch]);

  useEffect(() => {
    if (!data) return;
    const newest = data.latest?.[0]?.id ?? 0;
    if (seen.current !== null && newest > seen.current && "Notification" in window && Notification.permission === "granted" && document.hidden) {
      new Notification(data.latest[0].title, { body: data.latest[0].body, dir: "rtl", lang: "fa" });
    }
    seen.current = newest;
  }, [data]);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="relative grid h-10 w-10 cursor-pointer place-items-center rounded-lg hover:bg-muted" aria-label={data?.count ? `${formatNumber(Math.min(data.count, 99))} اعلان خوانده‌نشده` : "اعلان‌ها"}>
          <Bell className="h-5 w-5" />
          {!!data?.count && (
            <span className="absolute right-1.5 top-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-accent px-1 text-[10px] font-bold text-accent-foreground" aria-hidden="true">{formatNumber(Math.min(data.count, 99))}</span>
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-80">
        <DropdownMenuLabel>اعلان‌های تازه</DropdownMenuLabel>
        {data?.latest?.length ? data.latest.map((n) => (
          <DropdownMenuItem key={n.id} asChild>
            <Link href={n.url && n.url.startsWith("/") ? n.url : `/${panel}/notifications`} onClick={() => post(`/notifications/${n.id}/read/`).then(() => refetch())}
              className="flex-col !items-start !gap-0.5">
              <span className="font-semibold">{n.title}</span>
              <span className="line-clamp-2 text-xs text-muted-foreground">{n.body}</span>
              <span className="text-[11px] text-muted-foreground">{relativeTime(n.created_at)}</span>
            </Link>
          </DropdownMenuItem>
        )) : <p className="px-3 py-4 text-center text-sm text-muted-foreground">اعلان خوانده‌نشده‌ای ندارید</p>}
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild><Link href={`/${panel}/notifications`} className="justify-center font-semibold text-primary">مشاهده همه</Link></DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function PanelSwitcher({ user }: { user: User }) {
  const panels = Object.values(PANELS).filter((p) => p.roles.some((r) => user.roles.includes(r)));
  if (panels.length < 2) return null;
  return (
    <>
      <DropdownMenuSeparator />
      <DropdownMenuLabel>تغییر پنل</DropdownMenuLabel>
      {panels.map((p) => (
        <DropdownMenuItem key={p.key} asChild><Link href={`/${p.key}`}>{p.title}</Link></DropdownMenuItem>
      ))}
    </>
  );
}

export function PanelShell({ panel, children }: { panel: keyof typeof PANELS; children: ReactNode }) {
  const config = PANELS[panel];
  const { user, access, hydrated, setUser, clear } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const allowed = !!user && config.roles.some((r) => user.roles.includes(r));

  useEffect(() => {
    if (!hydrated) return;
    if (!access) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
      return;
    }
    api<User>("/auth/me/").then(setUser).catch(() => undefined);
  }, [hydrated, access]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => setMobileOpen(false), [pathname]);

  // Signed in but without a role for this panel (e.g. switched accounts): go to the user's own panel automatically.
  useEffect(() => {
    if (hydrated && user && !allowed) router.replace(homeFor(user));
  }, [hydrated, user, allowed, router]);

  const activeHref = useMemo(() => {
    const all = config.groups.flatMap((g) => g.items.map((i) => i.href));
    return all.filter((h) => pathname === h || pathname.startsWith(h + "/")).sort((a, b) => b.length - a.length)[0];
  }, [pathname, config]);

  if (!hydrated || !access || !user) return <div className="p-6"><LoadingBlock rows={6} /></div>;
  if (!allowed) {
    return (
      <main id="main" className="grid min-h-screen place-items-center p-6 text-center">
        <div>
          <h1 className="text-lg font-bold">در حال انتقال به پنل شما…</h1>
          <p className="mt-2 text-sm text-muted-foreground">حساب شما نقش لازم برای «{config.title}» را ندارد.</p>
          <Button asChild className="mt-5"><Link href={homeFor(user)}>رفتن به پنل من</Link></Button>
        </div>
      </main>
    );
  }

  const logout = async () => {
    try {
      await bff("logout"); // blacklists the refresh token server-side and clears the httpOnly cookie
    } finally {
      clear();
      router.replace("/login");
    }
  };

  const sidebar = (
    <nav className="flex h-full flex-col" aria-label={config.title}>
      <div className="flex h-16 items-center justify-between border-b px-5">
        <Logo />
        <button className="rounded-md p-1 lg:hidden" onClick={() => setMobileOpen(false)} aria-label="بستن منو"><X className="h-5 w-5" /></button>
      </div>
      <div className="flex-1 space-y-5 overflow-y-auto px-3 py-4 scrollbar-thin">
        {config.groups.map((g) => (
          <div key={g.title || "main"}>
            {g.title && <p className="mb-1.5 px-3 text-[11px] font-bold uppercase tracking-wide text-muted-foreground">{g.title}</p>}
            <ul className="space-y-0.5">
              {g.items.map((item) => {
                const active = item.href === activeHref;
                return (
                  <li key={item.href}>
                    <Link href={item.href} aria-current={active ? "page" : undefined}
                      className={cn("flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors",
                        active ? "bg-primary-soft font-semibold text-primary" : "text-foreground/80 hover:bg-muted hover:text-foreground")}>
                      <item.icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
      {panel === "mechanic" && user.workshop && (
        <div className="border-t p-4 text-xs">
          <p className="font-semibold">{user.workshop.name}</p>
          {user.workshop.verification_status !== "approved" && <p className="mt-1 text-warning">در انتظار تأیید مدیریت</p>}
        </div>
      )}
      {panel === "supplier" && user.supplier && (
        <div className="border-t p-4 text-xs">
          <p className="font-semibold">{user.supplier.name}</p>
          {user.supplier.verification_status !== "approved" && <p className="mt-1 text-warning">در انتظار تأیید مدیریت</p>}
        </div>
      )}
    </nav>
  );

  return (
    <div className="min-h-screen lg:pr-64">
      <aside className="fixed inset-y-0 right-0 z-40 hidden w-64 border-l bg-card lg:block no-print">{sidebar}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 right-0 w-72 max-w-[85%] bg-card shadow-lift">{sidebar}</aside>
        </div>
      )}
      <header className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b bg-card/85 px-4 backdrop-blur-md no-print sm:px-6">
        <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setMobileOpen(true)} aria-label="باز کردن منو"><Menu className="h-5 w-5" /></Button>
        <p className="hidden text-sm font-semibold text-muted-foreground sm:block">{config.title}</p>
        <div className="flex-1" />
        <Link href={`/search`} className="grid h-10 w-10 place-items-center rounded-lg hover:bg-muted" aria-label="جستجو"><Search className="h-5 w-5" /></Link>
        <ThemeToggle />
        <NotificationBell panel={panel} />
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-muted" aria-label="منوی کاربر">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-primary-soft text-sm font-bold text-primary">{user.first_name?.[0] ?? "؟"}</span>
              <span className="hidden max-w-[140px] truncate text-sm font-medium sm:inline">{user.full_name || user.phone}</span>
              <ChevronDown className="h-4 w-4 text-muted-foreground" />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuLabel><span className="ltr block text-left">{user.phone}</span></DropdownMenuLabel>
            <DropdownMenuItem asChild><Link href={`/${panel}/settings`}><UserIcon /> حساب کاربری</Link></DropdownMenuItem>
            <PanelSwitcher user={user} />
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={logout} className="text-destructive"><LogOut /> خروج</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </header>
      <main id="main" className="mx-auto max-w-[1400px] px-4 py-6 animate-fade-up sm:px-6 lg:py-8">{children}</main>
    </div>
  );
}
