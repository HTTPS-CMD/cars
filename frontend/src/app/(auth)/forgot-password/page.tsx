"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PhoneInput } from "@/components/ui/phone-input";
import { Label } from "@/components/ui/misc";
import { OtpInput, ResendButton, useOtp } from "@/features/common/otp-field";
import { post } from "@/lib/api";
import { toEnDigits } from "@/lib/format";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const otp = useOtp("reset");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otp.sentTo) return otp.send(phone);
    if (password.length < 8) return toast.error("رمز عبور باید حداقل ۸ کاراکتر باشد.");
    setBusy(true);
    try {
      const r = await post("/auth/password/reset/", { phone: toEnDigits(phone), code, new_password: password });
      toast.success(r.detail);
      router.push("/login");
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <h1 className="text-2xl font-bold">بازیابی رمز عبور</h1>
      <p className="mt-2 text-sm text-muted-foreground">کد تأیید به شماره موبایل ثبت‌شده ارسال می‌شود.</p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <div><Label htmlFor="phone">شماره موبایل</Label><PhoneInput id="phone" value={phone} disabled={!!otp.sentTo} onChange={setPhone} required /></div>
        {otp.sentTo && (
          <>
            <OtpInput value={code} onChange={setCode} devCode={otp.devCode} />
            <ResendButton cooldown={otp.cooldown} busy={otp.busy} onClick={() => otp.send(phone)} />
            <div><Label htmlFor="np">رمز عبور جدید</Label><Input id="np" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></div>
          </>
        )}
        <Button type="submit" className="w-full" size="lg" loading={busy || otp.busy}>{otp.sentTo ? "تغییر رمز عبور" : "دریافت کد تأیید"}</Button>
      </form>
      <p className="mt-6 text-center text-sm"><Link href="/login" className="text-primary">بازگشت به ورود</Link></p>
    </>
  );
}
