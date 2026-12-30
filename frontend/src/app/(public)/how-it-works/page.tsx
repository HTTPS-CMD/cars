import { Bell, Building2, CalendarCheck, Car, ClipboardCheck, FileText, PackageSearch, Store, Truck, Wrench } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/misc";
import { PublicHero } from "@/features/common/public-content";

export const metadata = { title: "نحوه کار" };

const FLOWS = [
  { title: "مالکان خودرو", icon: Car, cta: ["/register?type=customer", "شروع رایگان"], steps: [
    [Car, "خودرو را ثبت کنید", "برند، مدل، سال و کارکرد فعلی را وارد کنید."], [Bell, "برنامه سرویس بگیرید", "موعد هر سرویس بر اساس قواعد سازنده محاسبه می‌شود."],
    [CalendarCheck, "نوبت رزرو کنید", "تعمیرگاه را بر اساس فاصله و امتیاز انتخاب کنید."], [FileText, "سابقه را نگه دارید", "فاکتور، قطعات و گارانتی خودکار ثبت می‌شود."]] },
  { title: "تعمیرگاه‌ها", icon: Wrench, cta: ["/register?type=mechanic", "ثبت تعمیرگاه"], steps: [
    [Building2, "پروفایل و ساعات کاری", "خدمات، نرخ‌ها، ظرفیت و شعب را تعریف کنید."], [ClipboardCheck, "پذیرش و بازدید", "خودرو را پذیرش کنید، چک‌لیست بازدید و عکس ثبت کنید."],
    [FileText, "برآورد و تأیید", "برآورد هزینه را برای تأیید مشتری بفرستید."], [PackageSearch, "تأمین قطعه", "از بازار خرید کنید یا استعلام قیمت بگیرید."]] },
  { title: "تأمین‌کنندگان", icon: Store, cta: ["/register?type=supplier", "ثبت تأمین‌کننده"], steps: [
    [Store, "کاتالوگ کالا", "کالاها را دستی یا با فایل اکسل وارد کنید."], [Car, "سازگاری خودرو", "سازگاری ساختاریافته با برند، مدل و سال تعریف کنید."],
    [PackageSearch, "پاسخ به استعلام", "به RFQ تعمیرگاه‌ها پیشنهاد قیمت بدهید."], [Truck, "ارسال و تسویه", "سفارش را ارسال و تسویه را از کیف پول درخواست کنید."]] },
];

export default function HowItWorks() {
  return (
    <>
      <PublicHero title="CARS چگونه کار می‌کند؟" subtitle="سه مسیر، یک پلتفرم یکپارچه." />
      <div className="container space-y-10 py-14">
        {FLOWS.map((f) => (
          <Card key={f.title} className="p-6 sm:p-8">
            <div className="mb-6 flex items-center justify-between gap-4"><h2 className="flex items-center gap-3 text-xl font-bold"><f.icon className="h-7 w-7 text-primary" />{f.title}</h2>
              <Button asChild variant="secondary"><Link href={f.cta[0]}>{f.cta[1]}</Link></Button></div>
            <ol className="grid gap-4 md:grid-cols-4">
              {f.steps.map(([Icon, t, d]: any, i) => (
                <li key={t} className="rounded-xl bg-muted/50 p-4"><span className="text-xs font-bold text-primary">مرحله {(i + 1).toLocaleString("fa-IR")}</span>
                  <Icon className="mt-2 h-6 w-6 text-primary" /><p className="mt-2 font-semibold">{t}</p><p className="mt-1 text-sm leading-7 text-muted-foreground">{d}</p></li>
              ))}
            </ol>
          </Card>
        ))}
      </div>
    </>
  );
}
