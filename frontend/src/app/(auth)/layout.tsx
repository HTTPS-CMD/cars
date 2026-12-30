import type { Metadata } from "next";
import { CalendarCheck, Gauge, ShieldCheck } from "lucide-react";

import { Logo } from "@/components/shared/logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_520px]">
      <aside className="relative hidden overflow-hidden bg-ink p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 grid-pattern" aria-hidden />
        <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-primary/40 blur-3xl" aria-hidden />
        <Logo light className="relative" />
        <div className="relative max-w-md space-y-6">
          <h2 className="text-3xl font-black leading-[1.5]">همه‌چیز خودروی شما،<br /><span className="text-accent">در یک پلتفرم.</span></h2>
          <ul className="space-y-4 text-white/80">
            <li className="flex gap-3"><Gauge className="h-6 w-6 shrink-0 text-accent" />یادآور هوشمند سرویس بر اساس کیلومتر و زمان</li>
            <li className="flex gap-3"><CalendarCheck className="h-6 w-6 shrink-0 text-accent" />نوبت‌دهی آنلاین از تعمیرگاه‌های تأییدشده</li>
            <li className="flex gap-3"><ShieldCheck className="h-6 w-6 shrink-0 text-accent" />سوابق دیجیتال سرویس و گارانتی ماندگار</li>
          </ul>
        </div>
        <p className="relative text-xs text-white/40">CARS — پلتفرم یکپارچه خدمات خودرو</p>
      </aside>
      <main id="main" className="relative flex items-center justify-center px-4 py-10 sm:px-10">
        <ThemeToggle className="absolute left-4 top-4" />
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden"><Logo /></div>
          {children}
        </div>
      </main>
    </div>
  );
}

export const metadata: Metadata = { robots: { index: false, follow: false } };
