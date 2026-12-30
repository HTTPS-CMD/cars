"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PhoneInput } from "@/components/ui/phone-input";
import { Label } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { MfaStep, type MfaChallenge } from "@/features/common/mfa-step";
import { OtpInput, ResendButton, useOtp } from "@/features/common/otp-field";
import { bff } from "@/lib/api";
import { postLoginTarget } from "@/lib/redirect";
import { toEnDigits } from "@/lib/format";
import { useAuth } from "@/stores/auth";

function LoginForm() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const setSession = useAuth((s) => s.setSession);
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const otp = useOtp("login");
  const [mfa, setMfa] = useState<MfaChallenge | null>(null);

  const finish = (data: any) => {
    // Staff get a second-factor challenge instead of tokens.
    if (data.mfa_required || data.mfa_setup_required) {
      setMfa({ token: data.mfa_token, kind: data.mfa_required ? "verify" : "setup" });
      return;
    }
    setSession(data);
    toast.success(`خوش آمدید ${data.user.first_name || ""}`);
    router.replace(postLoginTarget(next, data.user));
  };
  const loginPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      finish(await bff("login", { phone: toEnDigits(phone), password }));
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  const loginOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otp.sentTo) return otp.send(phone);
    setBusy(true);
    try {
      finish(await bff("login-otp", { phone: toEnDigits(phone), code }));
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (mfa) return <MfaStep challenge={mfa} onDone={finish} onCancel={() => setMfa(null)} />;

  return (
    <>
      <h1 className="text-2xl font-bold">ورود به CARS</h1>
      <p className="mt-2 text-sm text-muted-foreground">با شماره موبایل خود وارد شوید.</p>
      <Tabs defaultValue="password" className="mt-6">
        <TabsList className="grid w-full grid-cols-2"><TabsTrigger value="password">رمز عبور</TabsTrigger><TabsTrigger value="otp">کد یکبارمصرف</TabsTrigger></TabsList>
        <TabsContent value="password">
          <form onSubmit={loginPassword} className="space-y-4">
            <div><Label htmlFor="phone">شماره موبایل</Label><PhoneInput id="phone" value={phone} onChange={setPhone} required /></div>
            <div><div className="flex items-center justify-between"><Label htmlFor="password">رمز عبور</Label><Link href="/forgot-password" className="text-xs text-primary hover:underline">فراموشی رمز</Link></div>
              <Input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></div>
            <Button type="submit" className="w-full" size="lg" loading={busy}>ورود</Button>
          </form>
        </TabsContent>
        <TabsContent value="otp">
          <form onSubmit={loginOtp} className="space-y-4">
            <div><Label htmlFor="phone2">شماره موبایل</Label><PhoneInput id="phone2" value={phone} disabled={!!otp.sentTo} onChange={setPhone} required /></div>
            {otp.sentTo && <><OtpInput value={code} onChange={setCode} devCode={otp.devCode} /><ResendButton cooldown={otp.cooldown} busy={otp.busy} onClick={() => otp.send(phone)} /></>}
            <Button type="submit" className="w-full" size="lg" loading={busy || otp.busy}>{otp.sentTo ? "ورود" : "دریافت کد تأیید"}</Button>
          </form>
        </TabsContent>
      </Tabs>
      <p className="mt-6 text-center text-sm text-muted-foreground">حساب ندارید؟ <Link href="/register" className="font-semibold text-primary">ثبت‌نام کنید</Link></p>
    </>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}
