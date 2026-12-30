"use client";

import {
  ArrowLeft, BadgeCheck, Bell, Building2, CalendarCheck, Car, ClipboardList, Gauge, Package, PackageSearch, Search, ShieldCheck, Sparkles, Star, Store,
  Truck, Wrench,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Rating } from "@/components/shared/misc";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, Skeleton } from "@/components/ui/misc";
import { ProductCard } from "@/features/marketplace/marketplace";
import { FAQ_ITEMS, FaqList } from "@/features/common/public-content";
import { useApi } from "@/hooks/use-api";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

const ICONS: Record<string, any> = { droplet: Gauge, wrench: Wrench, zap: Sparkles, car: Car, disc: ShieldCheck, cog: Wrench, battery: Bell };

function HeroSearch() {
  const [tab, setTab] = useState<"service" | "mechanic" | "parts">("service");
  const [q, setQ] = useState("");
  const [city, setCity] = useState("");
  const router = useRouter();
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (city) params.set("city", city);
    router.push(tab === "parts" ? `/marketplace?${params}` : tab === "mechanic" ? `/mechanics?${params}` : `/workshops?${params}`);
  };
  const tabs = [["service", "خدمات خودرو", Wrench], ["mechanic", "مکانیک", Building2], ["parts", "قطعه یدکی", Package]] as const;
  return (
    <div className="rounded-2xl bg-card p-2 shadow-lift">
      <div className="flex gap-1 p-1" role="tablist" aria-label="نوع جستجو">
        {tabs.map(([k, l, Icon]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={cn("flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold transition-colors", tab === k ? "bg-primary-soft text-primary" : "text-muted-foreground hover:bg-muted")}>
            <Icon className="h-4 w-4" />{l}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="flex flex-col gap-2 p-1 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute right-3 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input className="h-12 border-0 bg-muted/60 pr-10 text-base text-foreground" aria-label="عبارت جستجو"
            placeholder={tab === "parts" ? "نام قطعه یا کد فنی؛ مثلاً لنت ۲۰۶" : tab === "mechanic" ? "نام تعمیرگاه یا تخصص" : "مثلاً تعویض روغن، عیب‌یابی، برق خودرو"} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {tab !== "parts" && <Input className="h-12 border-0 bg-muted/60 text-foreground sm:w-40" aria-label="شهر" placeholder="شهر" value={city} onChange={(e) => setCity(e.target.value)} />}
        <Button type="submit" size="lg" variant="accent" className="h-12 px-8">جستجو</Button>
      </form>
    </div>
  );
}

function Section({ title, subtitle, href, children, className }: { title: string; subtitle?: string; href?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("py-16", className)}>
      <div className="container">
        <div className="mb-8 flex items-end justify-between gap-4">
          <div><h2 className="text-2xl font-black sm:text-3xl">{title}</h2>{subtitle && <p className="mt-2 text-muted-foreground">{subtitle}</p>}</div>
          {href && <Link href={href} className="flex shrink-0 items-center gap-1 text-sm font-semibold text-primary hover:underline">مشاهده همه <ArrowLeft className="h-4 w-4" /></Link>}
        </div>
        {children}
      </div>
    </section>
  );
}

export type HomeInitial = { stats?: any; cats?: any; workshops?: any; suppliers?: any; products?: any; reviews?: any };

export function HomeView({ initial = {} }: { initial?: HomeInitial }) {
  const stats = useApi<any>("/meta/stats/", undefined, { initialData: initial.stats ?? undefined });
  const cats = useApi<any[]>("/services/categories/", undefined, { initialData: initial.cats ?? undefined });
  const workshops = useApi<any>("/workshops/", { ordering: "rating", page_size: 4 }, { initialData: initial.workshops ?? undefined });
  const suppliers = useApi<any>("/suppliers/", { page_size: 4 }, { initialData: initial.suppliers ?? undefined });
  const products = useApi<any>("/products/", { ordering: "popular", page_size: 8 }, { initialData: initial.products ?? undefined });
  const reviews = useApi<any[]>("/meta/featured-reviews/", undefined, { initialData: initial.reviews ?? undefined });

  return (
    <>
      {/* hero */}
      <section className="relative overflow-hidden bg-ink pb-24 pt-16 text-white sm:pt-24">
        <div className="absolute inset-0 grid-pattern" aria-hidden />
        <div className="absolute -left-40 top-0 h-[500px] w-[500px] rounded-full bg-primary/40 blur-[120px]" aria-hidden />
        <div className="container relative grid items-center gap-12 lg:grid-cols-[1.1fr_0.9fr]">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs text-white/80"><BadgeCheck className="h-4 w-4 text-accent" />تعمیرگاه‌ها و تأمین‌کنندگان احرازشده</span>
            <h1 className="mt-5 text-4xl font-black leading-[1.35] sm:text-5xl">نگهداری هوشمند خودرو،<br /><span className="text-accent">از سرویس تا قطعه.</span></h1>
            <p className="mt-5 max-w-xl text-lg leading-8 text-white/70">سوابق سرویس خودرو را دیجیتال نگه دارید، یادآور دقیق سرویس دوره‌ای دریافت کنید، از تعمیرگاه‌های معتبر نوبت بگیرید و قطعه را مستقیم از تأمین‌کننده عمده تهیه کنید.</p>
            <div className="mt-8 max-w-2xl"><HeroSearch /></div>
            <div className="mt-8 flex flex-wrap gap-3 text-sm">
              <Link href="/register?type=customer" className="rounded-lg border border-white/15 px-4 py-2 hover:bg-white/10">برای مالکان خودرو</Link>
              <Link href="/register?type=mechanic" className="rounded-lg border border-white/15 px-4 py-2 hover:bg-white/10">برای تعمیرگاه‌ها</Link>
              <Link href="/register?type=supplier" className="rounded-lg border border-white/15 px-4 py-2 hover:bg-white/10">برای تأمین‌کنندگان</Link>
            </div>
          </div>
          <div className="hidden lg:block">
            <div className="relative rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur">
              <p className="text-sm text-white/60">برنامه سرویس — پژو ۲۰۶</p>
              {[["تعویض روغن موتور", 86, "۳۰۰ کیلومتر مانده", "bg-accent"], ["فیلتر هوا", 54, "۶٬۹۰۰ کیلومتر مانده", "bg-emerald-400"], ["لنت ترمز جلو", 72, "۸٬۴۰۰ کیلومتر مانده", "bg-sky-400"]].map(([l, v, h, c]) => (
                <div key={l as string} className="mt-4">
                  <div className="flex justify-between text-sm"><span>{l}</span><span className="text-white/60">{h}</span></div>
                  <div className="mt-2 h-2 rounded-full bg-white/10"><div className={cn("h-2 rounded-full", c as string)} style={{ width: `${v}%` }} /></div>
                </div>
              ))}
              <div className="mt-6 flex items-center gap-3 rounded-xl bg-card p-3 text-foreground">
                <CalendarCheck className="h-9 w-9 rounded-lg bg-primary-soft p-2 text-primary" />
                <div className="text-sm"><p className="font-bold">نوبت تأیید شد</p><p className="text-muted-foreground">فردا ساعت ۱۰:۰۰ — تعویض روغن</p></div>
              </div>
              <p className="mt-3 text-center text-[11px] text-white/40">نمونه رابط کاربری</p>
            </div>
          </div>
        </div>
      </section>

      {/* stats */}
      <div className="container relative -mt-12">
        <Card className="grid grid-cols-2 divide-x divide-x-reverse p-2 sm:grid-cols-4">
          {[["تعمیرگاه تأییدشده", stats.data?.workshops, Building2], ["تأمین‌کننده فعال", stats.data?.suppliers, Store], ["قطعه در بازار", stats.data?.products, Package], ["خودروی ثبت‌شده", stats.data?.vehicles, Car]].map(([l, v, Icon]: any) => (
            <div key={l} className="flex items-center gap-3 p-4">
              <Icon className="h-8 w-8 shrink-0 text-primary" aria-hidden />
              <div><p className="text-2xl font-black tabular-nums">{v === undefined ? "…" : formatNumber(v)}</p><p className="text-xs text-muted-foreground">{l}</p></div>
            </div>
          ))}
        </Card>
      </div>

      <Section title="خدمات پرطرفدار" subtitle="خدمت مورد نیاز را انتخاب کنید تا نزدیک‌ترین تعمیرگاه‌های متخصص را ببینید." href="/services">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {cats.isLoading ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />) : cats.data?.slice(0, 12).map((c) => {
            const Icon = ICONS[c.icon] ?? Wrench;
            return (
              <Link key={c.id} href={`/workshops?category=${c.id}`} className="group rounded-xl border bg-card p-4 transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-lift">
                <Icon className="h-7 w-7 text-primary" aria-hidden />
                <p className="mt-3 font-bold group-hover:text-primary">{c.name}</p>
                <p className="text-xs text-muted-foreground">{formatNumber(c.workshops_count)} تعمیرگاه</p>
              </Link>
            );
          })}
        </div>
      </Section>

      <Section title="تعمیرگاه‌های برتر" subtitle="بر اساس امتیاز واقعی مشتریان پس از دریافت خدمت" href="/workshops" className="bg-card">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {workshops.isLoading ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-36 rounded-xl" />) : workshops.data?.results?.slice(0, 4).map((w: any) => (
            <Link key={w.id} href={`/workshops/${encodeURIComponent(w.slug)}`} className="rounded-xl border p-4 transition-shadow hover:shadow-lift">
              <div className="flex items-center gap-3"><span className="grid h-12 w-12 place-items-center rounded-xl bg-primary-soft text-lg font-black text-primary">{w.name[0]}</span>
                <div className="min-w-0"><p className="truncate font-bold">{w.name}</p><p className="text-xs text-muted-foreground">{w.type_display} · {w.city}</p></div></div>
              <div className="mt-3 flex items-center justify-between"><Rating value={w.rating_avg} count={w.rating_count} />{w.home_service && <span className="text-xs text-success">خدمات در محل</span>}</div>
            </Link>
          ))}
        </div>
      </Section>

      <Section title="قطعات پرفروش" subtitle="قیمت عمده پلکانی، موجودی لحظه‌ای و سازگاری دقیق با خودرو" href="/marketplace">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {products.isLoading ? Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="aspect-[3/4] rounded-xl" />) : products.data?.results?.slice(0, 8).map((p: any) => <ProductCard key={p.id} p={p} base="/marketplace" />)}
        </div>
      </Section>

      <Section title="تأمین‌کنندگان تأییدشده" href="/suppliers" className="bg-card">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {suppliers.data?.results?.slice(0, 4).map((s: any) => (
            <Link key={s.id} href={`/suppliers/${encodeURIComponent(s.slug)}`} className="rounded-xl border p-4 transition-shadow hover:shadow-lift">
              <p className="font-bold">{s.company_name}</p><p className="mt-1 text-xs text-muted-foreground">{s.business_type_display} · {s.city}</p>
              <div className="mt-3 flex items-center justify-between text-xs"><Rating value={s.rating_avg} count={s.rating_count} /><span className="text-muted-foreground">{formatNumber(s.products_count)} کالا</span></div>
            </Link>
          ))}
        </div>
      </Section>

      <Section title="CARS چگونه کار می‌کند؟">
        <div className="grid gap-6 md:grid-cols-4">
          {[[Car, "ثبت خودرو", "مشخصات و کارکرد خودرو را ثبت کنید؛ برنامه سرویس بر اساس دستورالعمل سازنده ساخته می‌شود."],
            [Bell, "یادآوری به‌موقع", "پیش از موعد سرویس با پیامک و اعلان باخبر می‌شوید؛ بر اساس کیلومتر یا زمان."],
            [CalendarCheck, "نوبت آنلاین", "تعمیرگاه مناسب را با فیلتر فاصله، امتیاز و قیمت پیدا کنید و زمان آزاد را رزرو کنید."],
            [ClipboardList, "سابقه ماندگار", "فاکتور، قطعات تعویضی و گارانتی در شناسنامه دیجیتال خودرو ثبت می‌شود."]].map(([Icon, t, d]: any, i) => (
            <div key={t} className="relative rounded-xl border bg-card p-6">
              <span className="absolute left-4 top-4 text-4xl font-black text-muted">{formatNumber(i + 1)}</span>
              <Icon className="h-8 w-8 text-primary" aria-hidden /><p className="mt-4 font-bold">{t}</p><p className="mt-2 text-sm leading-7 text-muted-foreground">{d}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section title="چرا CARS؟" className="bg-card">
        <div className="grid gap-6 md:grid-cols-3">
          {[[ShieldCheck, "ارائه‌دهندگان احرازشده", "مدارک هر تعمیرگاه و تأمین‌کننده پیش از فعال‌سازی توسط تیم ما بررسی می‌شود."],
            [Gauge, "شفافیت هزینه", "برآورد هزینه قبل از تعمیر برای تأیید شما ارسال می‌شود؛ هیچ هزینه‌ای بدون موافقت اضافه نمی‌شود."],
            [Truck, "زنجیره تأمین یکپارچه", "تعمیرگاه‌ها قطعه را مستقیم از عمده‌فروش و با قیمت پلکانی تهیه می‌کنند."],
            [PackageSearch, "استعلام قیمت (RFQ)", "برای قطعات خاص از چند تأمین‌کننده هم‌زمان پیشنهاد بگیرید و مقایسه کنید."],
            [Star, "نظرات واقعی", "فقط مشتریانی که خدمت یا خرید را تکمیل کرده‌اند می‌توانند امتیاز دهند."],
            [BadgeCheck, "گارانتی دیجیتال", "گارانتی قطعات و خدمات ثبت و پیش از انقضا به شما یادآوری می‌شود."]].map(([Icon, t, d]: any) => (
            <div key={t} className="flex gap-4"><Icon className="h-10 w-10 shrink-0 rounded-xl bg-primary-soft p-2 text-primary" aria-hidden /><div><p className="font-bold">{t}</p><p className="mt-1 text-sm leading-7 text-muted-foreground">{d}</p></div></div>
          ))}
        </div>
      </Section>

      {!!reviews.data?.length && (
        <Section title="تجربه کاربران" subtitle={stats.data?.avg_rating ? `میانگین امتیاز ثبت‌شده: ${formatNumber(stats.data.avg_rating)} از ۵` : undefined}>
          <div className="grid gap-4 md:grid-cols-3">
            {reviews.data.slice(0, 3).map((r) => (
              <Card key={r.id} className="p-5"><Rating value={r.rating} /><p className="mt-3 text-sm leading-7">«{r.comment}»</p>
                <p className="mt-4 text-xs text-muted-foreground"><span className="font-semibold text-foreground">{r.author}</span> — {r.target}</p></Card>
            ))}
          </div>
        </Section>
      )}

      <section className="py-16">
        <div className="container">
          <div className="relative overflow-hidden rounded-3xl bg-gradient-to-l from-primary to-ink p-8 text-white sm:p-12">
            <div className="absolute inset-0 grid-pattern opacity-50" aria-hidden />
            <div className="relative grid items-center gap-6 md:grid-cols-[1fr_auto]">
              <div><h2 className="text-2xl font-black sm:text-3xl">تعمیرگاه یا فروشگاه قطعه دارید؟</h2>
                <p className="mt-3 max-w-xl leading-8 text-white/75">نوبت‌دهی، سفارش تعمیر، انبار، خرید قطعه و گزارش مالی را در یک نرم‌افزار مدیریت کنید. با طرح پایه رایگان شروع کنید.</p></div>
              <div className="flex flex-wrap gap-3"><Button asChild size="lg" variant="accent"><Link href="/register?type=mechanic">ثبت تعمیرگاه</Link></Button>
                <Button asChild size="lg" variant="outline" className="border-white/30 bg-transparent text-white hover:bg-white/10"><Link href="/pricing">مشاهده تعرفه‌ها</Link></Button></div>
            </div>
          </div>
        </div>
      </section>

      <Section title="سؤالات متداول" href="/faq" className="bg-card"><FaqList items={FAQ_ITEMS.slice(0, 5)} /></Section>
    </>
  );
}
