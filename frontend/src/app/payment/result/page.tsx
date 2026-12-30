"use client";

import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/misc";
import { post } from "@/lib/api";
import { formatToman } from "@/lib/format";
import { homeFor, useAuth } from "@/stores/auth";

function Result() {
  const sp = useSearchParams();
  const user = useAuth((s) => s.user);
  const [state, setState] = useState<{ loading: boolean; payment?: any; error?: string }>({ loading: true });
  const called = useRef(false);
  useEffect(() => {
    if (called.current) return;
    called.current = true;
    const authority = sp.get("authority") || sp.get("Authority");
    const status = sp.get("status") || sp.get("Status");
    post("/finance/payments/verify/", { authority, status }).then((payment) => setState({ loading: false, payment })).catch((e) => setState({ loading: false, error: e.message }));
  }, [sp]);
  const ok = state.payment?.status === "succeeded";
  return (
    <main id="main" className="grid min-h-screen place-items-center bg-muted px-4">
      <Card className="w-full max-w-md p-8 text-center" role="status">
        {state.loading ? <Loader2 className="mx-auto h-10 w-10 animate-spin text-primary" /> : ok ? <CheckCircle2 className="mx-auto h-12 w-12 text-success" /> : <XCircle className="mx-auto h-12 w-12 text-destructive" />}
        <h1 className="mt-4 text-lg font-bold">{state.loading ? "در حال بررسی تراکنش..." : ok ? "پرداخت با موفقیت انجام شد" : "پرداخت ناموفق بود"}</h1>
        {state.payment && <p className="mt-2 text-sm text-muted-foreground">{formatToman(state.payment.amount)} · کد پیگیری: <span className="ltr">{state.payment.ref_id || "—"}</span></p>}
        {state.error && <p className="mt-2 text-sm text-destructive">{state.error}</p>}
        {!state.loading && <Button asChild className="mt-6"><Link href={user ? homeFor(user) : "/"}>بازگشت به پنل</Link></Button>}
      </Card>
    </main>
  );
}

export default function Page() {
  return <Suspense><Result /></Suspense>;
}
