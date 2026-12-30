"use client";

import { FlaskConical } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/misc";
import { formatToman } from "@/lib/format";

function Sandbox() {
  const sp = useSearchParams();
  const router = useRouter();
  const authority = sp.get("authority");
  const go = (status: string) => router.replace(`/payment/result?authority=${authority}&status=${status}`);
  return (
    <main id="main" className="grid min-h-screen place-items-center bg-muted px-4">
      <Card className="w-full max-w-md p-6 text-center">
        <FlaskConical className="mx-auto h-10 w-10 text-warning" aria-hidden />
        <h1 className="mt-3 text-lg font-bold">درگاه پرداخت آزمایشی</h1>
        <p className="mt-2 text-sm text-muted-foreground">این درگاه فقط در محیط توسعه/آزمایش فعال است و هیچ پرداخت واقعی انجام نمی‌شود.</p>
        <p className="mt-4 text-2xl font-black tabular-nums">{formatToman(Number(sp.get("amount") || 0))}</p>
        <p className="ltr mt-1 text-xs text-muted-foreground">{authority}</p>
        <div className="mt-6 grid grid-cols-2 gap-2">
          <Button variant="success" onClick={() => go("OK")}>پرداخت موفق</Button>
          <Button variant="outline" onClick={() => go("NOK")}>انصراف</Button>
        </div>
      </Card>
    </main>
  );
}

export default function Page() {
  return <Suspense><Sandbox /></Suspense>;
}
