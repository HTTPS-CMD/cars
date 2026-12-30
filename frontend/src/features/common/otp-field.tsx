"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/misc";
import { post } from "@/lib/api";
import { formatNumber, toEnDigits } from "@/lib/format";

export function useOtp(purpose: "register" | "login" | "reset") {
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [cooldown, setCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [devCode, setDevCode] = useState<string | null>(null);
  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown(cooldown - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);
  const send = async (phone: string) => {
    setBusy(true);
    try {
      const r = await post("/auth/otp/request/", { phone: toEnDigits(phone), purpose });
      setSentTo(phone);
      setCooldown(60);
      setDevCode(r.debug_code ?? null);
      toast.success("کد تأیید پیامک شد.");
      return true;
    } catch (e: any) {
      toast.error(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { sentTo, cooldown, busy, send, devCode, reset: () => setSentTo(null) };
}

export function OtpInput({ value, onChange, devCode }: { value: string; onChange: (v: string) => void; devCode?: string | null }) {
  return (
    <div>
      <Label htmlFor="otp">کد تأیید ۶ رقمی</Label>
      <Input id="otp" inputMode="numeric" autoComplete="one-time-code" dir="ltr" maxLength={6} className="h-12 text-center text-xl tracking-[0.5em]"
        value={value} onChange={(e) => onChange(toEnDigits(e.target.value).replace(/\D/g, "").slice(0, 6))} autoFocus />
      {devCode && <p className="mt-1 rounded-md bg-warning-soft px-2 py-1 text-xs text-warning">محیط توسعه — کد: <span className="ltr font-bold">{devCode}</span></p>}
    </div>
  );
}

export function ResendButton({ cooldown, onClick, busy }: { cooldown: number; onClick: () => void; busy: boolean }) {
  return (
    <Button type="button" variant="link" size="sm" disabled={cooldown > 0} loading={busy} onClick={onClick}>
      {cooldown > 0 ? `ارسال مجدد تا ${formatNumber(cooldown)} ثانیه دیگر` : "ارسال مجدد کد"}
    </Button>
  );
}
