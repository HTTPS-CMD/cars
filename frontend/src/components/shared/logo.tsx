import Link from "next/link";

import { cn } from "@/lib/utils";

export function Logo({ className, light }: { className?: string; light?: boolean }) {
  return (
    <Link href="/" className={cn("inline-flex items-center gap-2 font-black tracking-tight", className)} aria-label="CARS — صفحه اصلی">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary text-primary-foreground shadow-sm">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M5 16h14l-1.6-5.2A2 2 0 0 0 15.5 9.4h-7a2 2 0 0 0-1.9 1.4Z" />
          <circle cx="7.5" cy="16.5" r="1.8" />
          <circle cx="16.5" cy="16.5" r="1.8" />
          <path d="M3 13h2M19 13h2" />
        </svg>
      </span>
      <span className={cn("text-xl", light ? "text-white" : "text-foreground")} dir="ltr">CARS</span>
    </Link>
  );
}
