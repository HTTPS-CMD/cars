"use client";

import { Check, Copy, Download, KeyRound, ShieldCheck } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { bff, post } from "@/lib/api";
import { formatNumber, toEnDigits } from "@/lib/format";

export interface MfaChallenge { token: string; kind: "verify" | "setup" }

/** Second step of staff login: enter an authenticator (or recovery) code, or enrol an authenticator first. */
export function MfaStep({ challenge, onDone, onCancel }: { challenge: MfaChallenge; onDone: (session: any) => void; onCancel: () => void }) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [issued, setIssued] = useState<{ session: any; codes: string[] } | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (challenge.kind !== "setup") return;
    bff("mfa-setup", { mfa_token: challenge.token }).then(setSetup).catch((e) => { toast.error(e.message); onCancel(); });
  }, [challenge]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = { mfa_token: challenge.token, code: toEnDigits(code).trim() };
      if (challenge.kind === "verify") {
        onDone(await bff("mfa-verify", payload));
      } else {
        const r = await bff("mfa-confirm", payload);
        setIssued({ session: { access: r.access, user: r.user }, codes: r.recovery_codes });
      }
    } catch (err: any) {
      toast.error(err.message);
      if (err.code === "mfa_token_invalid") onCancel();
    } finally {
      setBusy(false);
    }
  };

  if (issued) {
    const text = issued.codes.join("\n");
    return (
      <div className="space-y-4">
        <h1 className="flex items-center gap-2 text-xl font-bold"><ShieldCheck className="h-6 w-6 text-success" /> تأیید دومرحله‌ای فعال شد</h1>
        <p className="text-sm text-muted-foreground">این <b>کدهای بازیابی</b> فقط همین یک‌بار نمایش داده می‌شوند. اگر گوشی خود را گم کنید، فقط با همین کدها می‌توانید وارد شوید. هر کد یک‌بار قابل استفاده است.</p>
        <ul className="grid grid-cols-2 gap-2 rounded-xl border bg-muted/40 p-4 font-mono text-sm ltr" dir="ltr">{issued.codes.map((c) => <li key={c}>{c}</li>)}</ul>
        <div className="flex gap-2">
          <Button type="button" variant="outline" size="sm" onClick={() => navigator.clipboard.writeText(text).then(() => toast.success("کپی شد."))}><Copy /> کپی</Button>
          <Button type="button" variant="outline" size="sm" onClick={() => {
            const a = document.createElement("a");
            a.href = URL.createObjectURL(new Blob([text + "\n"], { type: "text/plain" }));
            a.download = "cars-recovery-codes.txt";
            a.click();
            URL.revokeObjectURL(a.href);
          }}><Download /> دانلود</Button>
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm"><input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} /> کدها را در جای امن ذخیره کردم</label>
        <Button className="w-full" size="lg" disabled={!saved} onClick={() => onDone(issued.session)}><Check /> ادامه</Button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <h1 className="flex items-center gap-2 text-xl font-bold"><KeyRound className="h-6 w-6 text-primary" /> {challenge.kind === "setup" ? "راه‌اندازی تأیید دومرحله‌ای" : "تأیید دومرحله‌ای"}</h1>
      {challenge.kind === "setup" ? (
        <>
          <p className="text-sm text-muted-foreground">حساب شما نقش مدیریتی دارد و باید با برنامه‌ی احراز هویت (Google Authenticator، Microsoft Authenticator، Authy یا مشابه) محافظت شود.</p>
          <ol className="list-decimal space-y-1 pr-5 text-sm"><li>برنامه‌ی احراز هویت را باز کنید و QR زیر را اسکن کنید.</li><li>کد ۶ رقمی نمایش‌داده‌شده را در کادر پایین وارد کنید.</li></ol>
          {setup ? (
            <div className="flex flex-col items-center gap-3 rounded-xl border p-4">
              <div className="rounded-lg bg-white p-3"><QRCodeSVG value={setup.otpauth_uri} size={168} level="M" /></div>
              <p className="text-xs text-muted-foreground">اگر نمی‌توانید اسکن کنید، این کلید را دستی وارد کنید:</p>
              <code className="ltr select-all break-all rounded bg-muted px-2 py-1 text-xs" dir="ltr">{setup.secret.match(/.{1,4}/g)?.join(" ")}</code>
            </div>
          ) : <div className="h-52 animate-pulse rounded-xl bg-muted" aria-busy="true" />}
        </>
      ) : (
        <p className="text-sm text-muted-foreground">کد ۶ رقمی برنامه‌ی احراز هویت خود را وارد کنید. اگر به گوشی دسترسی ندارید، یکی از کدهای بازیابی را بنویسید.</p>
      )}
      <div>
        <Label htmlFor="mfa-code">کد تأیید</Label>
        <Input id="mfa-code" dir="ltr" inputMode="text" autoComplete="one-time-code" autoFocus placeholder="123456" maxLength={16} value={code} onChange={(e) => setCode(e.target.value)} required />
      </div>
      <Button type="submit" className="w-full" size="lg" loading={busy} disabled={challenge.kind === "setup" && !setup}>{challenge.kind === "setup" ? "تأیید و فعال‌سازی" : "تأیید و ورود"}</Button>
      <button type="button" className="w-full cursor-pointer text-center text-xs text-muted-foreground hover:underline" onClick={onCancel}>بازگشت به ورود</button>
    </form>
  );
}

/** Security tab card for staff accounts: shows 2FA status and lets the user replace their recovery codes. */
export function MfaSettings() {
  const q = useApi<{ required: boolean; enabled: boolean; recovery_codes_left: number }>("/auth/mfa/status/");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [codes, setCodes] = useState<string[] | null>(null);
  if (!q.data || (!q.data.required && !q.data.enabled)) return null;
  const regenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await post("/auth/mfa/recovery-codes/", { code: toEnDigits(code).trim() });
      setCodes(r.recovery_codes);
      setCode("");
      q.refetch();
      toast.success("کدهای بازیابی جدید ساخته شد؛ کدهای قبلی دیگر کار نمی‌کنند.");
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="mt-6 max-w-lg">
      <CardHeader><CardTitle>تأیید دومرحله‌ای</CardTitle><Badge tone={q.data.enabled ? "success" : "warning"}>{q.data.enabled ? "فعال" : "غیرفعال"}</Badge></CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground">برای حساب‌های مدیریتی اجباری است. کدهای بازیابی باقی‌مانده: <b>{formatNumber(q.data.recovery_codes_left)}</b></p>
        {codes ? (
          <div className="space-y-2"><ul className="grid grid-cols-2 gap-2 rounded-xl border bg-muted/40 p-4 font-mono text-sm" dir="ltr">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
            <p className="text-xs text-destructive">این کدها فقط همین‌جا نمایش داده می‌شوند؛ همین حالا ذخیره‌شان کنید.</p>
            <Button size="sm" variant="outline" onClick={() => setCodes(null)}>ذخیره کردم</Button></div>
        ) : q.data.enabled && (
          <form onSubmit={regenerate} className="space-y-2">
            <Label htmlFor="mfa-regen">برای ساخت کدهای بازیابی جدید، کد فعلی برنامه‌ی احراز هویت را وارد کنید</Label>
            <div className="flex gap-2"><Input id="mfa-regen" dir="ltr" inputMode="numeric" autoComplete="one-time-code" maxLength={8} value={code} onChange={(e) => setCode(e.target.value)} required /><Button type="submit" variant="outline" loading={busy}>ساخت کدهای جدید</Button></div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
