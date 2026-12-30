import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

export const FAQ_ITEMS: [string, string][] = [
  ["یادآور سرویس دوره‌ای چگونه کار می‌کند؟", "پس از ثبت خودرو و کارکرد آن، سامانه بر اساس قواعد سرویس متناسب با برند، مدل، موتور و سال تولید، موعد هر سرویس را بر حسب کیلومتر و زمان محاسبه می‌کند. با به‌روزرسانی کارکرد یا ثبت سرویس جدید، برنامه به‌صورت خودکار به‌روز می‌شود و پیش از موعد پیامک و اعلان دریافت می‌کنید."],
  ["آیا تعمیرگاه‌ها و تأمین‌کنندگان بررسی می‌شوند؟", "بله. هر تعمیرگاه و تأمین‌کننده پیش از دسترسی کامل به بازار، مدارک هویتی و پروانه کسب خود را بارگذاری می‌کند و تیم CARS آن را بررسی و تأیید می‌کند."],
  ["اگر هزینه تعمیر بیشتر از برآورد شود چه می‌شود؟", "هرگونه افزایش در هزینه یا دامنه کار پس از تأیید شما، نیازمند تأیید مجدد است و تعمیرگاه تا دریافت تأیید شما نمی‌تواند کار را ادامه دهد."],
  ["پرداخت‌ها چگونه انجام می‌شود؟", "از طریق درگاه بانکی متصل به شبکه شتاب یا کیف پول CARS. بازپرداخت‌ها به کیف پول شما واریز می‌شود و تمام تراکنش‌ها در دفتر مالی غیرقابل‌تغییر ثبت می‌شوند."],
  ["سوابق سرویس خودرو با فروش خودرو چه می‌شود؟", "با انتقال مالکیت از داخل پنل، سوابق سرویس (در صورت تأیید شما) به مالک جدید منتقل می‌شود؛ همچنین می‌توانید لینک گزارش سوابق را با خریدار به اشتراک بگذارید."],
  ["تأمین‌کنندگان چگونه قیمت عمده تعیین می‌کنند؟", "هر تأمین‌کننده برای هر کالا پله‌های قیمتی بر اساس تعداد، قیمت ویژه زمان‌دار و قیمت اختصاصی برای مشتریان خاص تعریف می‌کند؛ قیمت نهایی همیشه توسط سرور محاسبه می‌شود."],
  ["استعلام قیمت (RFQ) چیست؟", "تعمیرگاه می‌تواند برای یک یا چند قطعه درخواست قیمت ثبت کند؛ تأمین‌کنندگان مرتبط پیشنهاد خود را با قیمت، زمان تحویل و گارانتی ارسال می‌کنند و تعمیرگاه بهترین پیشنهاد را به سفارش تبدیل می‌کند."],
  ["اطلاعات شماره شاسی و پلاک من امن است؟", "شماره شاسی و موتور هرگز به‌صورت عمومی نمایش داده نمی‌شود و تعمیرگاه‌ها فقط با رضایت شما و برای مدت محدود به اطلاعات خودرو دسترسی دارند."],
];

export function FaqList({ items }: { items: [string, string][] }) {
  return (
    <div className="mx-auto max-w-3xl divide-y rounded-xl border bg-card">
      {items.map(([q, a]) => (
        <details key={q} className="group p-5 [&_summary::-webkit-details-marker]:hidden">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">{q}<ChevronDown className="h-5 w-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" /></summary>
          <p className="mt-3 text-sm leading-8 text-muted-foreground">{a}</p>
        </details>
      ))}
    </div>
  );
}

export function PublicHero({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <section className="relative overflow-hidden bg-ink py-14 text-white">
      <div className="absolute inset-0 grid-pattern" aria-hidden />
      <div className="container relative">
        <h1 className="text-3xl font-black sm:text-4xl">{title}</h1>
        {subtitle && <p className="mt-3 max-w-2xl leading-8 text-white/70">{subtitle}</p>}
        {children}
      </div>
    </section>
  );
}

export function Prose({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-3xl space-y-5 text-[15px] leading-8 text-foreground/90 [&_h2]:mt-8 [&_h2]:text-xl [&_h2]:font-bold [&_li]:mr-5 [&_ul]:list-disc">{children}</div>;
}
