"use client";

import { Mail, MapPin, Phone } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/misc";
import { PublicHero } from "@/features/common/public-content";
import { useApi } from "@/hooks/use-api";
import { useAuth } from "@/stores/auth";

export default function ContactPage() {
  const meta = useApi<any>("/meta/");
  const user = useAuth((s) => s.user);
  return (
    <>
      <PublicHero title="تماس با ما" subtitle="پاسخگوی سؤالات، پیشنهادها و شکایات شما هستیم." />
      <div className="container grid gap-5 py-12 md:grid-cols-3">
        <Card className="p-6"><Phone className="h-7 w-7 text-primary" /><p className="mt-3 font-bold">تلفن پشتیبانی</p><p className="ltr mt-1 text-muted-foreground">{meta.data?.support_phone ?? "—"}</p></Card>
        <Card className="p-6"><Mail className="h-7 w-7 text-primary" /><p className="mt-3 font-bold">تیکت و گفتگو</p><p className="mt-1 text-sm text-muted-foreground">پاسخ سریع‌تر از طریق تیکت داخل پنل کاربری</p>
          <Button asChild size="sm" className="mt-3"><Link href={user ? "/customer/support" : "/login?next=/customer/support"}>ثبت تیکت</Link></Button></Card>
        <Card className="p-6"><MapPin className="h-7 w-7 text-primary" /><p className="mt-3 font-bold">ساعات پاسخگویی</p><p className="mt-1 text-sm text-muted-foreground">شنبه تا چهارشنبه ۸ تا ۱۸، پنجشنبه ۸ تا ۱۳</p></Card>
      </div>
    </>
  );
}
