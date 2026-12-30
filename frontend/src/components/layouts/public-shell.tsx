"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { Logo } from "@/components/shared/logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { homeFor, useAuth } from "@/stores/auth";

const LINKS = [
  { href: "/services", label: "خدمات خودرو" },
  { href: "/workshops", label: "تعمیرگاه‌ها" },
  { href: "/marketplace", label: "بازار قطعات" },
  { href: "/suppliers", label: "تأمین‌کنندگان" },
  { href: "/how-it-works", label: "نحوه کار" },
  { href: "/pricing", label: "تعرفه‌ها" },
];

export function PublicHeader() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const { user, hydrated } = useAuth();
  useEffect(() => setOpen(false), [pathname]);
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-ink/90 text-white backdrop-blur-md">
      <div className="container flex h-16 items-center gap-6">
        <Logo light />
        <nav className="hidden flex-1 items-center gap-1 lg:flex" aria-label="ناوبری اصلی">
          {LINKS.map((l) => (
            <Link key={l.href} href={l.href} className={cn("rounded-lg px-3 py-2 text-sm text-white/80 transition-colors hover:bg-white/10 hover:text-white",
              pathname.startsWith(l.href) && "bg-white/10 text-white")}>
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="mr-auto hidden items-center gap-2 lg:flex">
          <ThemeToggle className="text-white/80 hover:bg-white/10 hover:text-white" />
          {hydrated && user ? (
            <Button asChild variant="accent"><Link href={homeFor(user)}>ورود به پنل</Link></Button>
          ) : (
            <>
              <Button asChild variant="ghost" className="text-white hover:bg-white/10 hover:text-white"><Link href="/login">ورود</Link></Button>
              <Button asChild variant="accent"><Link href="/register">ثبت‌نام رایگان</Link></Button>
            </>
          )}
        </div>
        <ThemeToggle className="mr-auto text-white/80 hover:bg-white/10 hover:text-white lg:hidden" />
        <button className="rounded-lg p-2 hover:bg-white/10 lg:hidden" onClick={() => setOpen(!open)} aria-label="منو" aria-expanded={open}>
          {open ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
        </button>
      </div>
      {open && (
        <nav className="border-t border-white/10 px-4 pb-4 lg:hidden" aria-label="ناوبری موبایل">
          {LINKS.map((l) => <Link key={l.href} href={l.href} className="block rounded-lg px-3 py-3 text-sm hover:bg-white/10">{l.label}</Link>)}
          <div className="mt-3 grid grid-cols-2 gap-2">
            {user ? <Button asChild variant="accent" className="col-span-2"><Link href={homeFor(user)}>ورود به پنل</Link></Button> : (
              <>
                <Button asChild variant="outline" className="border-white/20 bg-transparent text-white"><Link href="/login">ورود</Link></Button>
                <Button asChild variant="accent"><Link href="/register">ثبت‌نام</Link></Button>
              </>
            )}
          </div>
        </nav>
      )}
    </header>
  );
}

export function PublicFooter() {
  const cols = [
    { title: "CARS", links: [["/about", "درباره ما"], ["/how-it-works", "نحوه کار"], ["/pricing", "تعرفه‌ها"], ["/contact", "تماس با ما"]] },
    { title: "خدمات", links: [["/workshops", "یافتن تعمیرگاه"], ["/mechanics", "یافتن مکانیک"], ["/services", "خدمات خودرو"], ["/marketplace", "بازار قطعات"]] },
    { title: "کسب‌وکارها", links: [["/register?type=mechanic", "ثبت تعمیرگاه"], ["/register?type=supplier", "ثبت تأمین‌کننده"], ["/suppliers", "فهرست تأمین‌کنندگان"], ["/faq", "سؤالات متداول"]] },
    { title: "قوانین", links: [["/terms", "قوانین و مقررات"], ["/privacy", "حریم خصوصی"]] },
  ];
  return (
    <footer className="bg-ink text-white/80">
      <div className="container grid gap-10 py-14 sm:grid-cols-2 lg:grid-cols-5">
        <div className="lg:col-span-1">
          <Logo light />
          <p className="mt-4 text-sm leading-7 text-white/60">زیست‌بوم دیجیتال خدمات خودرو: از نگهداری و تعمیر تا تأمین عمده قطعات.</p>
        </div>
        {cols.map((c) => (
          <div key={c.title}>
            <p className="mb-3 text-sm font-bold text-white">{c.title}</p>
            <ul className="space-y-2 text-sm">
              {c.links.map(([href, label]) => <li key={href}><Link className="hover:text-white" href={href}>{label}</Link></li>)}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-white/10 py-5 text-center text-xs text-white/50">© {new Date().toLocaleDateString("fa-IR-u-ca-persian", { year: "numeric" })} CARS — تمامی حقوق محفوظ است.</div>
    </footer>
  );
}

export function PublicShell({ children }: { children: ReactNode }) {
  return (
    <>
      <PublicHeader />
      <main id="main">{children}</main>
      <PublicFooter />
    </>
  );
}
