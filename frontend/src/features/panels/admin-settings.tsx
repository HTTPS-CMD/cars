"use client";

import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { DatabaseZap, KeyRound, Palette, RefreshCw, Send, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { ConfirmButton } from "@/components/shared/confirm";
import { ErrorState, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, Label, Switch } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { api, patch, post } from "@/lib/api";
import { brandCss } from "@/lib/brand";
import { formatNumber } from "@/lib/format";
import { useAuth } from "@/stores/auth";

const GROUP_FA: Record<string, string> = { general: "عمومی", finance: "مالی", loyalty: "وفاداری", providers: "سرویس‌ها", notifications: "اعلان‌ها", branding: "برند" };
const SOURCE_FA: Record<string, [string, string]> = { panel: ["ذخیره‌شده در پنل", "ok"], env: ["از تنظیمات سرور", "pending"], none: ["تنظیم نشده", "inactive"] };

/** Applies the brand colour to the open page right away (the server render catches up after the cache is refreshed). */
function applyBrandLive(hex: string) {
  const css = brandCss(hex);
  let el = document.getElementById("brand-live") as HTMLStyleElement | null;
  if (!el) {
    el = document.createElement("style");
    el.id = "brand-live";
    document.head.appendChild(el);
  }
  el.textContent = css ?? "";
}

async function refreshPublicCache(scope: "meta" | "all" = "meta") {
  try {
    await fetch("/bff/revalidate", { method: "POST", headers: { Authorization: `Bearer ${useAuth.getState().access ?? ""}`, "Content-Type": "application/json" }, body: JSON.stringify({ scope }) });
  } catch { /* the change still applies to this tab; other visitors get it within a minute */ }
}

/** Clears every cache the site uses (server settings cache, rendered pages, cached API data, this browser's query cache) so changes show at once. */
async function purgeSiteCache(qc: QueryClient, router: ReturnType<typeof useRouter>) {
  await post("/admin/cache/clear/");
  await refreshPublicCache("all");
  await qc.invalidateQueries();
  router.refresh();
}

function CacheCard() {
  const qc = useQueryClient();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><RefreshCw className="h-4 w-4" aria-hidden /> کش سایت</CardTitle></CardHeader>
      <CardContent className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-muted-foreground">اگر تغییری (مثلاً ساخت داده‌ی نمایشی یا ویرایش محتوا) هنوز روی سایت دیده نمی‌شود، کش را پاک کنید. همه‌ی صفحات از بازدید بعدی تازه ساخته می‌شوند. به کاربران و نشست‌های ورود آسیبی نمی‌زند.</p>
        <Button loading={busy} onClick={async () => { setBusy(true); try { await purgeSiteCache(qc, router); toast.success("کش سایت پاک شد؛ تغییرات همین حالا نمایش داده می‌شوند."); } catch (e: any) { toast.error(e.message); } finally { setBusy(false); } }}>
          <RefreshCw /> پاک‌کردن کش سایت
        </Button>
      </CardContent>
    </Card>
  );
}

// ------------------------------------------------------------------ brand colour
function BrandCard({ current, onSaved }: { current: string; onSaved: () => void }) {
  const [hex, setHex] = useState(current || "#1D4ED8");
  const [busy, setBusy] = useState(false);
  const valid = /^#[0-9a-fA-F]{6}$/.test(hex);
  const change = (v: string) => {
    setHex(v);
    if (/^#[0-9a-fA-F]{6}$/.test(v)) applyBrandLive(v); // live preview while choosing
  };
  const save = async () => {
    setBusy(true);
    try {
      await patch("/admin/settings/", { brand_primary_color: hex });
      applyBrandLive(hex);
      await refreshPublicCache();
      toast.success("رنگ برند ذخیره شد و همین حالا اعمال شد.");
      onSaved();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><Palette className="h-4 w-4" aria-hidden /> رنگ اصلی برند</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <input type="color" aria-label="انتخاب رنگ" value={valid ? hex : "#1d4ed8"} onChange={(e) => change(e.target.value)} className="h-11 w-14 cursor-pointer rounded-lg border bg-card p-1" />
          <Input dir="ltr" value={hex} onChange={(e) => change(e.target.value.trim())} className="max-w-40 font-mono" aria-label="کد رنگ" maxLength={7} />
          <Button loading={busy} disabled={!valid} onClick={save}>ذخیره و اعمال</Button>
          <Button variant="outline" onClick={() => change("#1D4ED8")}>بازگشت به رنگ پیش‌فرض</Button>
        </div>
        <p className="text-xs text-muted-foreground">با انتخاب رنگ، پیش‌نمایش در همین صفحه دیده می‌شود. بعد از «ذخیره»، برای همه‌ی بازدیدکنندگان اعمال می‌شود.</p>
      </CardContent>
    </Card>
  );
}

// ------------------------------------------------------------------ demo data
function DemoCard({ demo, onChanged }: { demo: any; onChanged: () => void }) {
  const qc = useQueryClient();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const done = async (msg: string) => {
    toast.success(msg);
    try { await purgeSiteCache(qc, router); } catch { /* the cache button on this page can be used manually */ }
    onChanged();
  };
  const seed = async () => {
    setBusy(true);
    try {
      await post("/admin/demo/", { password });
      setOpen(false);
      setPassword("");
      await done("داده‌ی نمایشی ساخته شد.");
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><DatabaseZap className="h-4 w-4" aria-hidden /> داده‌ی نمایشی</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">
          با یک کلیک، تعمیرگاه، تأمین‌کننده، قطعه، مشتری، نوبت، سفارش و تعمیر نمونه ساخته می‌شود تا سایت و پنل‌ها پر دیده شوند. همه‌ی رکوردها نمونه هستند و می‌توانید با یک کلیک پاکشان کنید.
          حساب‌های نمایشی سطح دسترسی مدیریتی ندارند و هیچ پیامکی به شماره‌هایشان ارسال نمی‌شود.
        </p>
        <div className="flex flex-wrap gap-2 text-sm">
          <StatusBadge status={demo.seeded ? "active" : "inactive"} label={demo.seeded ? "ساخته شده" : "ساخته نشده"} />
          {demo.seeded && <span className="text-muted-foreground">{formatNumber(demo.workshops)} تعمیرگاه · {formatNumber(demo.suppliers)} تأمین‌کننده · {formatNumber(demo.products)} قطعه · {formatNumber(demo.users)} حساب</span>}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={demo.seeded} onClick={() => setOpen(true)}><DatabaseZap /> ساخت داده‌ی نمایشی</Button>
          <ConfirmButton variant="outline" title="داده‌ی نمایشی پاک شود؟" description="تعمیرگاه‌ها، تأمین‌کننده‌ها، قطعات، سفارش‌ها و حساب‌های نمایشی حذف می‌شوند. داده‌ی واقعی دست‌نخورده می‌ماند."
            disabled={!demo.seeded} confirmText="پاک شود"
            onConfirm={async () => { try { await api("/admin/demo/", { method: "DELETE" }); await done("داده‌ی نمایشی پاک شد."); } catch (e: any) { toast.error(e.message); throw e; } }}>
            <Trash2 /> پاک‌کردن داده‌ی نمایشی
          </ConfirmButton>
        </div>
      </CardContent>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="ساخت داده‌ی نمایشی" size="md">
          <div className="space-y-3">
            <p className="text-sm text-muted-foreground">ساخت چند ثانیه طول می‌کشد. اگر می‌خواهید با حساب‌های نمایشی (مثلاً مکانیک ۰۹۱۲۲۲۲۲۲۲۱ یا تأمین‌کننده ۰۹۱۲۳۳۳۳۳۳۱) وارد پنل‌ها شوید و آن‌ها را ببینید، یک رمز بگذارید؛ در غیر این صورت هیچ‌کس نمی‌تواند با آن حساب‌ها وارد شود.</p>
            <div className="space-y-1.5">
              <Label htmlFor="demo-pw">رمز حساب‌های نمایشی (اختیاری، حداقل ۱۰ کاراکتر)</Label>
              <Input id="demo-pw" type="password" dir="ltr" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setOpen(false)}>انصراف</Button>
              <Button loading={busy} disabled={!!password && password.length < 10} onClick={seed}>ساخت</Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

// ------------------------------------------------------------------ integrations
function Field({ item, value, onChange, onClear }: { item: any; value: any; onChange: (v: any) => void; onClear: () => void }) {
  const id = `f-${item.key}`;
  const [src, tone] = SOURCE_FA[item.source] ?? SOURCE_FA.none;
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Label htmlFor={id}>{item.label}</Label>
        <StatusBadge status={tone} label={src} />
      </div>
      {item.kind === "bool" ? (
        <div className="flex items-center gap-2"><Switch id={id} checked={!!value} onCheckedChange={onChange} /><span className="text-sm text-muted-foreground">{value ? "روشن" : "خاموش"}</span></div>
      ) : item.kind === "select" ? (
        <NativeSelect id={id} value={value ?? ""} onChange={(e) => onChange(e.target.value)}>{item.options.map((o: any) => <option key={o.value} value={o.value}>{o.label}</option>)}</NativeSelect>
      ) : item.kind === "secret" ? (
        <div className="flex gap-2">
          <Input id={id} type="password" dir="ltr" autoComplete="new-password" value={value ?? ""} placeholder={item.configured ? `ذخیره شده: ${item.masked} (برای تغییر، مقدار جدید بنویسید)` : "وارد کنید"} onChange={(e) => onChange(e.target.value)} />
          {item.configured && item.source === "panel" && <ConfirmButton variant="outline" size="default" title="کلید ذخیره‌شده حذف شود؟" confirmText="حذف" onConfirm={async () => { onClear(); }}><Trash2 /></ConfirmButton>}
        </div>
      ) : (
        <Input id={id} dir={item.kind === "int" || /host|email|sender|user/.test(item.key) ? "ltr" : undefined} type={item.kind === "int" ? "number" : "text"} value={value ?? ""} onChange={(e) => onChange(e.target.value)} />
      )}
      {item.help && <p className="text-xs text-muted-foreground">{item.help}</p>}
    </div>
  );
}

function IntegrationSection({ section, title, items, onSaved }: { section: string; title: string; items: any[]; onSaved: () => void }) {
  const initial = () => Object.fromEntries(items.map((i) => [i.key, i.kind === "secret" ? "" : i.value]));
  const [vals, setVals] = useState<Record<string, any>>(initial);
  const [busy, setBusy] = useState(false);
  const [testTo, setTestTo] = useState("");
  const [testing, setTesting] = useState(false);
  const save = async (clear: string[] = []) => {
    setBusy(true);
    try {
      const body: Record<string, any> = {};
      for (const i of items) {
        const v = vals[i.key];
        if (i.kind === "secret") { if (v) body[i.key] = v; }
        else if (v !== i.value) body[i.key] = v;
      }
      if (clear.length) body.clear = clear;
      if (!Object.keys(body).length) { toast.message("تغییری برای ذخیره وجود ندارد."); return; }
      await patch("/admin/settings/", body);
      toast.success("ذخیره شد و همین حالا اعمال شد.");
      onSaved();
      setVals((p) => Object.fromEntries(items.map((i) => [i.key, i.kind === "secret" ? "" : p[i.key]])));
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  const test = async () => {
    setTesting(true);
    try {
      const r = await post(section === "sms" ? "/admin/settings/test-sms/" : "/admin/settings/test-email/", section === "sms" ? { phone: testTo } : { to: testTo });
      toast.success(r.detail);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setTesting(false);
    }
  };
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><KeyRound className="h-4 w-4" aria-hidden /> {title}</CardTitle></CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((i) => <Field key={i.key} item={i} value={vals[i.key]} onChange={(v) => setVals((p) => ({ ...p, [i.key]: v }))} onClear={() => save([i.key])} />)}
        </div>
        <div className="flex flex-wrap items-end justify-between gap-3 border-t pt-4">
          {(section === "sms" || section === "email") ? (
            <div className="flex flex-wrap items-end gap-2">
              <div className="space-y-1.5">
                <Label htmlFor={`t-${section}`}>{section === "sms" ? "آزمایش ارسال به شماره" : "آزمایش ارسال به ایمیل"}</Label>
                <Input id={`t-${section}`} dir="ltr" value={testTo} placeholder={section === "sms" ? "09123456789" : "you@example.com"} onChange={(e) => setTestTo(e.target.value)} className="w-56" />
              </div>
              <Button variant="outline" loading={testing} disabled={!testTo} onClick={test}><Send /> ارسال آزمایشی</Button>
            </div>
          ) : <span />}
          <Button loading={busy} onClick={() => save()}>ذخیره</Button>
        </div>
        {section === "sms" && <p className="text-xs text-muted-foreground">ابتدا کلید و شماره‌ی خط را ذخیره کنید، بعد سرویس را روی «کاوه‌نگار» بگذارید و با «ارسال آزمایشی» مطمئن شوید پیامک می‌رسد. بعد از آن کاربران برای ثبت‌نام و ورود کد دریافت می‌کنند.</p>}
      </CardContent>
    </Card>
  );
}

// ------------------------------------------------------------------ page
export function AdminSettings() {
  const q = useApi<any>("/admin/settings/");
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error || !q.data) return <ErrorState message={(q.error as Error | null)?.message} onRetry={() => q.refetch()} />;
  const d = q.data;
  const refetch = () => q.refetch();
  const color = d.settings.find((s: any) => s.key === "brand_primary_color")?.value ?? "#1D4ED8";
  const groups: Record<string, any[]> = {};
  d.settings.filter((s: any) => s.key !== "brand_primary_color").forEach((s: any) => (groups[s.group] ??= []).push(s));
  const bySection: Record<string, any[]> = {};
  d.integrations.forEach((i: any) => (bySection[i.section] ??= []).push(i));
  // key={...} remounts a section after a save so its inputs show the fresh server values
  const sig = (items: any[]) => items.map((i) => `${i.key}:${i.configured}:${i.source}:${i.kind === "secret" ? "" : i.value}`).join("|");
  return (
    <>
      <PageHeader title="تنظیمات سامانه" description="همه‌ی تنظیمات این صفحه در پایگاه داده ذخیره می‌شود، بلافاصله اعمال می‌شود و نیازی به تغییر کد یا ریستارت سرور نیست. کلیدها رمزگذاری‌شده نگه‌داری و دوباره نمایش داده نمی‌شوند." />
      <div className="space-y-6">
        <CacheCard />
        <DemoCard demo={d.demo} onChanged={refetch} />
        <BrandCard key={color} current={color} onSaved={refetch} />
        {Object.entries(d.sections as Record<string, string>).map(([sec, title]) => bySection[sec] && <IntegrationSection key={sec + sig(bySection[sec])} section={sec} title={title} items={bySection[sec]} onSaved={refetch} />)}
        {Object.entries(groups).map(([g, rows]) => (
          <Card key={g}><CardHeader><CardTitle>{GROUP_FA[g] ?? g}</CardTitle></CardHeader><CardContent>
            <FormBuilder initial={Object.fromEntries(rows.map((s) => [s.key, s.value]))}
              fields={rows.map((s): FieldDef => ({ name: s.key, label: s.label, type: s.value_type === "bool" ? "switch" : s.value_type === "int" ? "number" : "text", help: s.description || undefined }))}
              onSubmit={async (b) => { try { await patch("/admin/settings/", b); toast.success("تنظیمات ذخیره شد."); refetch(); } catch (e: any) { toast.error(e.message); throw e; } }} />
          </CardContent></Card>
        ))}
        <p className="text-xs text-muted-foreground">محیط اجرا: <span className="ltr">{d.environment}</span> (فقط از تنظیمات سرور تغییر می‌کند).</p>
      </div>
    </>
  );
}
