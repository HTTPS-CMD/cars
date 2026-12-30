"use client";

import { Building2, Car, Store, Wrench } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/misc";
import { OtpInput, ResendButton, useOtp } from "@/features/common/otp-field";
import { ApiError, bff } from "@/lib/api";
import { toEnDigits, normalizePhoneInput } from "@/lib/format";
import { cn } from "@/lib/utils";
import { homeFor, useAuth } from "@/stores/auth";

const TYPES = [
  { value: "customer", label: "مالک خودرو", desc: "مدیریت خودرو، سرویس و نوبت", icon: Car },
  { value: "mechanic", label: "مکانیک / تعمیرگاه", desc: "مدیریت تعمیرگاه و نوبت‌ها", icon: Wrench },
  { value: "supplier", label: "تأمین‌کننده قطعه", desc: "فروش عمده و پاسخ به استعلام", icon: Store },
];

function RegisterForm() {
  const sp = useSearchParams();
  const router = useRouter();
  const setSession = useAuth((s) => s.setSession);
  const [type, setType] = useState(sp.get("type") || "customer");
  const [f, setF] = useState({ phone: "", first_name: "", last_name: "", password: "", business_name: "", city: "", referral_code: sp.get("ref") || "" });
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const otp = useOtp("register");
  const set = (k: string, v: string) => setF((s) => ({ ...s, [k]: v }));
  const isBusiness = type !== "customer";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!/^09\d{9}$/.test(toEnDigits(f.phone))) errs.phone = "شماره موبایل معتبر نیست.";
    if (!f.first_name.trim()) errs.first_name = "نام الزامی است.";
    if (!f.last_name.trim()) errs.last_name = "نام خانوادگی الزامی است.";
    if (f.password && f.password.length < 8) errs.password = "رمز عبور باید حداقل ۸ کاراکتر باشد.";
    if (isBusiness && !f.business_name.trim()) errs.business_name = "نام کسب‌وکار الزامی است.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    if (!otp.sentTo) return otp.send(f.phone);
    setBusy(true);
    try {
      const data = await bff("register", { ...f, phone: toEnDigits(f.phone), code, account_type: type });
      setSession(data);
      toast.success(isBusiness ? "ثبت‌نام انجام شد. پس از تکمیل پروفایل و تأیید مدیریت، امکانات کامل فعال می‌شود." : "ثبت‌نام با موفقیت انجام شد.");
      router.replace(homeFor(data.user));
    } catch (err: any) {
      if (err instanceof ApiError) setErrors(err.fieldErrors());
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  const field = (k: keyof typeof f, label: string, props: any = {}) => (
    <div>
      <Label htmlFor={k}>{label}</Label>
      <Input id={k} value={f[k]} onChange={(e) => set(k, k === "phone" ? normalizePhoneInput(e.target.value) : e.target.value)} aria-invalid={!!errors[k]} aria-describedby={errors[k] ? `${k}-e` : undefined} disabled={!!otp.sentTo && k === "phone"} {...props} />
      {errors[k] && <p id={`${k}-e`} className="mt-1 text-xs text-destructive">{errors[k]}</p>}
    </div>
  );

  return (
    <>
      <h1 className="text-2xl font-bold">ساخت حساب کاربری</h1>
      <p className="mt-2 text-sm text-muted-foreground">نوع حساب خود را انتخاب کنید.</p>
      <form onSubmit={submit} className="mt-6 space-y-4" noValidate>
        <fieldset className="grid gap-2 sm:grid-cols-3" disabled={!!otp.sentTo}>
          <legend className="sr-only">نوع حساب</legend>
          {TYPES.map((t) => (
            <button type="button" key={t.value} onClick={() => setType(t.value)} aria-pressed={type === t.value}
              className={cn("cursor-pointer rounded-xl border p-3 text-right transition-colors", type === t.value ? "border-primary bg-primary-soft ring-1 ring-primary" : "hover:bg-muted")}>
              <t.icon className={cn("h-5 w-5", type === t.value ? "text-primary" : "text-muted-foreground")} />
              <p className="mt-2 text-sm font-semibold">{t.label}</p><p className="text-[11px] leading-5 text-muted-foreground">{t.desc}</p>
            </button>
          ))}
        </fieldset>
        {field("phone", "شماره موبایل *", { type: "tel", inputMode: "numeric", dir: "ltr", placeholder: "09121234567", autoComplete: "tel" })}
        <div className="grid grid-cols-2 gap-3">{field("first_name", "نام *")}{field("last_name", "نام خانوادگی *")}</div>
        {isBusiness && <div className="grid grid-cols-2 gap-3">{field("business_name", type === "supplier" ? "نام شرکت *" : "نام تعمیرگاه *")}{field("city", "شهر")}</div>}
        {field("password", "رمز عبور (اختیاری)", { type: "password", autoComplete: "new-password" })}
        {field("referral_code", "کد معرف (اختیاری)", { dir: "ltr" })}
        {otp.sentTo && <><OtpInput value={code} onChange={setCode} devCode={otp.devCode} /><ResendButton cooldown={otp.cooldown} busy={otp.busy} onClick={() => otp.send(f.phone)} /></>}
        <Button type="submit" className="w-full" size="lg" loading={busy || otp.busy}>{otp.sentTo ? "تأیید و ساخت حساب" : "دریافت کد تأیید"}</Button>
        {isBusiness && <p className="flex gap-2 rounded-lg bg-primary-soft p-3 text-xs leading-6 text-primary"><Building2 className="h-4 w-4 shrink-0" />حساب‌های تعمیرگاه و تأمین‌کننده پس از بررسی مدارک توسط مدیریت، به امکانات کامل بازار دسترسی پیدا می‌کنند.</p>}
        <p className="text-center text-xs text-muted-foreground">با ثبت‌نام، <Link href="/terms" className="text-primary">قوانین</Link> و <Link href="/privacy" className="text-primary">حریم خصوصی</Link> را می‌پذیرید.</p>
      </form>
      <p className="mt-6 text-center text-sm text-muted-foreground">حساب دارید؟ <Link href="/login" className="font-semibold text-primary">وارد شوید</Link></p>
    </>
  );
}

export default function RegisterPage() {
  return <Suspense><RegisterForm /></Suspense>;
}
