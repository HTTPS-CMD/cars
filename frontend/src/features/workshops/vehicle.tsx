"use client";

import { AlertTriangle, CheckCircle2, Clock, Gauge } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Badge, Card, Label, Progress } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { ApiError, api, post, toFormData } from "@/lib/api";
import { formatKm, formatNumber, jDate, toEnDigits } from "@/lib/format";
import { cn } from "@/lib/utils";
import { JalaliDateInput } from "@/components/ui/jalali-date";
import { VinDecodeCard } from "./vehicle-parts";

const FUEL = [["gasoline", "بنزین"], ["diesel", "دیزل"], ["cng", "دوگانه‌سوز"], ["hybrid", "هیبرید"], ["electric", "برقی"], ["lpg", "گاز مایع"]];
const TRANS = [["manual", "دستی"], ["automatic", "اتوماتیک"], ["cvt", "CVT"], ["dct", "دوکلاچه"]];

export function VehicleForm({ initial, onSaved }: { initial?: any; onSaved: (v: any) => void }) {
  const [f, setF] = useState<any>({
    brand: initial?.brand ?? "", model: initial?.model ?? "", trim: initial?.trim ?? "", year: initial?.year ?? "", fuel_type: initial?.fuel_type ?? "gasoline",
    transmission: initial?.transmission ?? "manual", engine_capacity_cc: initial?.engine_capacity_cc ?? "", vin: "", engine_number: "", plate: initial?.plate ?? "",
    color: initial?.color ?? "", nickname: initial?.nickname ?? "", current_mileage: initial?.current_mileage ?? "", purchase_date: initial?.purchase_date ?? "", notes: initial?.notes ?? "",
  });
  const [image, setImage] = useState<File | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const brands = useApi<any[]>("/vehicles/brands/");
  const models = useApi<any[]>(f.brand ? "/vehicles/models/" : null, { brand: f.brand });
  const trims = useApi<any[]>(f.model ? "/vehicles/trims/" : null, { model: f.model });
  const set = (k: string, v: any) => setF((s: any) => ({ ...s, [k]: v }));
  const [vinInfo, setVinInfo] = useState<any>(null);
  const [decoding, setDecoding] = useState(false);
  const decode = async (raw: string) => {
    const vin = raw.replace(/[\s-]/g, "").toUpperCase();
    if (vin.length < 17) { setVinInfo(null); return; }
    setDecoding(true);
    try {
      const d = await post("/vehicles/decode-vin/", { vin });
      setVinInfo(d);
      if (d.valid && d.match !== "none") {
        setF((s: any) => ({
          ...s, vin: d.vin, brand: d.brand ? String(d.brand.id) : s.brand, model: d.model ? String(d.model.id) : (d.brand && String(d.brand.id) !== String(s.brand) ? "" : s.model),
          trim: d.trim ? String(d.trim.id) : (d.model ? "" : s.trim), year: d.suggested_year ?? s.year, fuel_type: d.fuel_type || s.fuel_type, transmission: d.transmission || s.transmission,
          engine_capacity_cc: s.engine_capacity_cc || d.engine_capacity_cc || "",
        }));
        toast.success("مشخصات خودرو از روی شماره‌ی شاسی تکمیل شد؛ لطفاً بررسی کنید.");
      }
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setDecoding(false);
    }
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!f.brand) errs.brand = "برند را انتخاب کنید.";
    if (!f.model) errs.model = "مدل را انتخاب کنید.";
    if (!f.year) errs.year = "سال تولید الزامی است.";
    if (!initial && f.current_mileage === "") errs.current_mileage = "کارکرد فعلی الزامی است.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    const body: any = { ...f, year: Number(toEnDigits(String(f.year))), engine_capacity_cc: f.engine_capacity_cc ? Number(toEnDigits(String(f.engine_capacity_cc))) : null,
      trim: f.trim || null, purchase_date: f.purchase_date || null };
    if (initial) delete body.current_mileage; else body.current_mileage = Number(toEnDigits(String(f.current_mileage)));
    if (!body.vin) delete body.vin;
    if (!body.engine_number) delete body.engine_number;
    try {
      const payload = image ? toFormData({ ...body, image }) : body;
      const v = await api(initial ? `/vehicles/${initial.id}/` : "/vehicles/", { method: initial ? "PATCH" : "POST", body: payload });
      toast.success(initial ? "اطلاعات خودرو به‌روزرسانی شد." : "خودرو ثبت شد و برنامه سرویس آن ساخته شد.");
      onSaved(v);
    } catch (err: any) {
      if (err instanceof ApiError) setErrors(err.fieldErrors());
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  const err = (k: string) => errors[k] && <p className="mt-1 text-xs text-destructive">{errors[k]}</p>;
  return (
    <form onSubmit={submit} className="space-y-6" noValidate>
      <div className="rounded-xl border bg-primary-soft/40 p-4">
        <Label htmlFor="vin">شماره شاسی (VIN) — تکمیل خودکار مشخصات</Label>
        <div className="mt-1 flex flex-col gap-2 sm:flex-row">
          <Input id="vin" dir="ltr" autoComplete="off" maxLength={20} placeholder={initial?.vin_masked || "۱۷ نویسه، مثلاً NAA..."} value={f.vin} className="sm:max-w-md"
            onChange={(e) => { const v = e.target.value.toUpperCase(); set("vin", v); if (v.replace(/[\s-]/g, "").length === 17) decode(v); else setVinInfo(null); }} />
          <Button type="button" variant="outline" loading={decoding} disabled={f.vin.replace(/[\s-]/g, "").length < 17} onClick={() => decode(f.vin)}>تشخیص خودرو</Button>
        </div>
        {err("vin")}
        <p className="mt-1 text-[11px] text-muted-foreground">با وارد کردن VIN، برند، مدل، سال و موتور تشخیص داده می‌شود و فهرست قطعات خودرو ثبت می‌گردد. شماره‌ی شاسی محرمانه است و به‌صورت عمومی نمایش داده نمی‌شود.</p>
        <VinDecodeCard info={vinInfo} />
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <div><Label htmlFor="brand">برند *</Label><NativeSelect id="brand" value={f.brand} aria-invalid={!!errors.brand} onChange={(e) => { set("brand", e.target.value); set("model", ""); set("trim", ""); }}>
          <option value="">انتخاب برند</option>{brands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</NativeSelect>{err("brand")}</div>
        <div><Label htmlFor="model">مدل *</Label><NativeSelect id="model" value={f.model} disabled={!f.brand} aria-invalid={!!errors.model} onChange={(e) => { set("model", e.target.value); set("trim", ""); }}>
          <option value="">انتخاب مدل</option>{models.data?.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</NativeSelect>{err("model")}</div>
        <div><Label htmlFor="trim">تیپ / موتور</Label><NativeSelect id="trim" value={f.trim} disabled={!f.model} onChange={(e) => set("trim", e.target.value)}>
          <option value="">نامشخص</option>{trims.data?.map((t) => <option key={t.id} value={t.id}>{t.name} {t.engine_name && `— ${t.engine_name}`}</option>)}</NativeSelect></div>
        <div><Label htmlFor="year">سال تولید *</Label><Input id="year" inputMode="numeric" placeholder="مثلاً ۱۳۹۸" value={f.year} aria-invalid={!!errors.year} onChange={(e) => set("year", e.target.value)} />{err("year")}</div>
        <div><Label htmlFor="fuel">سوخت</Label><NativeSelect id="fuel" value={f.fuel_type} onChange={(e) => set("fuel_type", e.target.value)}>{FUEL.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</NativeSelect></div>
        <div><Label htmlFor="trans">گیربکس</Label><NativeSelect id="trans" value={f.transmission} onChange={(e) => set("transmission", e.target.value)}>{TRANS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</NativeSelect></div>
        {!initial && <div><Label htmlFor="km">کارکرد فعلی (کیلومتر) *</Label><Input id="km" inputMode="numeric" dir="ltr" value={f.current_mileage} aria-invalid={!!errors.current_mileage} onChange={(e) => set("current_mileage", e.target.value.replace(/[^\d۰-۹]/g, ""))} />{err("current_mileage")}</div>}
        <div><Label htmlFor="plate">پلاک</Label><Input id="plate" placeholder="۱۲ ب ۳۴۵ ایران ۷۷" value={f.plate} onChange={(e) => set("plate", e.target.value)} />{err("plate")}</div>
        <div><Label htmlFor="nick">نام دلخواه</Label><Input id="nick" placeholder="مثلاً خودروی خانواده" value={f.nickname} onChange={(e) => set("nickname", e.target.value)} /></div>
        <div><Label htmlFor="color">رنگ</Label><Input id="color" value={f.color} onChange={(e) => set("color", e.target.value)} /></div>
        <div><Label htmlFor="cc">حجم موتور (سی‌سی)</Label><Input id="cc" inputMode="numeric" dir="ltr" value={f.engine_capacity_cc} onChange={(e) => set("engine_capacity_cc", e.target.value)} /></div>
        <div><Label htmlFor="pd">تاریخ خرید</Label><JalaliDateInput id="pd" value={f.purchase_date} onChange={(v) => set("purchase_date", v)} /></div>
        <div><Label htmlFor="en">شماره موتور</Label><Input id="en" dir="ltr" autoComplete="off" placeholder={initial?.engine_number_masked || ""} value={f.engine_number} onChange={(e) => set("engine_number", e.target.value)} /></div>
        <div><Label htmlFor="img">تصویر خودرو</Label><Input id="img" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setImage(e.target.files?.[0] ?? null)} /></div>
        <div className="sm:col-span-3"><Label htmlFor="notes">یادداشت</Label><Textarea id="notes" value={f.notes} onChange={(e) => set("notes", e.target.value)} /></div>
      </div>
      <div className="flex justify-end"><Button type="submit" size="lg" loading={busy}>{initial ? "ذخیره تغییرات" : "ثبت خودرو"}</Button></div>
    </form>
  );
}

export function ScheduleCard({ s }: { s: any }) {
  const tone = s.status === "overdue" ? "danger" : s.status === "upcoming" ? "warning" : "success";
  const Icon = s.status === "overdue" ? AlertTriangle : s.status === "upcoming" ? Clock : CheckCircle2;
  return (
    <Card className={cn("p-4", s.status === "overdue" && "border-destructive/30")}>
      <div className="flex items-start justify-between gap-2">
        <div><p className="font-semibold">{s.item_name}</p><p className="text-xs text-muted-foreground">{s.vehicle_name ?? ""}{s.rule_source && ` · ${s.rule_source}`}</p></div>
        <Badge tone={tone as any}><Icon className="h-3 w-3" />{s.status_display}</Badge>
      </div>
      <Progress className="mt-3" value={s.progress ?? 0} tone={tone as any} />
      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div><p className="text-muted-foreground">موعد کیلومتری</p><p className="font-semibold tabular-nums">{s.next_due_km ? formatKm(s.next_due_km) : "—"}</p>
          {s.remaining_km !== null && s.remaining_km !== undefined && <p className={s.remaining_km < 0 ? "text-destructive" : "text-muted-foreground"}>{s.remaining_km < 0 ? `${formatNumber(-s.remaining_km)} کیلومتر گذشته` : `${formatNumber(s.remaining_km)} کیلومتر مانده`}</p>}</div>
        <div><p className="text-muted-foreground">موعد زمانی</p><p className="font-semibold">{s.next_due_date ? jDate(s.next_due_date) : "—"}</p>
          {s.remaining_days !== null && s.remaining_days !== undefined && <p className={s.remaining_days < 0 ? "text-destructive" : "text-muted-foreground"}>{s.remaining_days < 0 ? `${formatNumber(-s.remaining_days)} روز گذشته` : `${formatNumber(s.remaining_days)} روز مانده`}</p>}</div>
      </div>
      <p className="mt-2 text-[11px] text-muted-foreground">{s.last_service_km ? `آخرین سرویس: ${formatKm(s.last_service_km)} — ${jDate(s.last_service_date)}` : "سابقه‌ای ثبت نشده؛ محاسبه از زمان ثبت خودرو"}
        {(s.mileage_interval_km || s.time_interval_days) && ` · بازه: ${s.mileage_interval_km ? formatKm(s.mileage_interval_km) : ""}${s.mileage_interval_km && s.time_interval_days ? " / " : ""}${s.time_interval_days ? `${formatNumber(s.time_interval_days)} روز` : ""}`}</p>
    </Card>
  );
}

export function MileageUpdate({ vehicle, onDone }: { vehicle: any; onDone: () => void }) {
  const [km, setKm] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  return (
    <form className="flex gap-2" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      try {
        await api(`/vehicles/${vehicle.id}/mileage/`, { method: "POST", body: { mileage: Number(toEnDigits(km)) } });
        toast.success("کارکرد به‌روزرسانی شد و برنامه سرویس دوباره محاسبه شد.");
        setKm("");
        onDone();
        router.refresh();
      } catch (err: any) {
        toast.error(err.message);
      } finally {
        setBusy(false);
      }
    }}>
      <div className="relative flex-1"><Gauge className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input className="pr-9" dir="ltr" inputMode="numeric" aria-label="کارکرد جدید" placeholder={`فعلی: ${vehicle.current_mileage}`} value={km} onChange={(e) => setKm(e.target.value.replace(/[^\d۰-۹]/g, ""))} /></div>
      <Button type="submit" loading={busy} disabled={!km}>ثبت کارکرد</Button>
    </form>
  );
}
