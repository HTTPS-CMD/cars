"use client";

import { Info, Pencil, Plus, RefreshCcw, ShoppingCart, Trash2 } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { ConfirmButton } from "@/components/shared/confirm";
import { EmptyState } from "@/components/shared/page";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Badge, Card, CardContent } from "@/components/ui/misc";
import { api, del, patch, post } from "@/lib/api";
import { formatKm, formatNumber, jDate, toFaDigits } from "@/lib/format";
import { cn } from "@/lib/utils";

export const PART_CATEGORIES: [string, string][] = [
  ["engine", "موتور"], ["transmission", "گیربکس و انتقال قدرت"], ["brake", "ترمز"], ["suspension", "جلوبندی و تعلیق"], ["steering", "فرمان"],
  ["cooling", "خنک‌کاری و تهویه"], ["electrical", "برق و جرقه"], ["fuel", "سوخت‌رسانی"], ["exhaust", "اگزوز"], ["filter", "فیلترها"],
  ["fluid", "روغن‌ها و مایعات"], ["wheel", "چرخ و لاستیک"], ["body", "بدنه و شیشه"], ["other", "سایر"],
];
const CAT_LABEL = Object.fromEntries(PART_CATEGORIES);

const PART_FIELDS: FieldDef[] = [
  { name: "category", label: "دسته", type: "select", required: true, options: PART_CATEGORIES.map(([value, label]) => ({ value, label })) },
  { name: "name", label: "نام قطعه", required: true }, { name: "oem_number", label: "کد فنی / OEM" }, { name: "quantity", label: "تعداد", type: "number", defaultValue: 1 },
  { name: "attributes", label: "مشخصات (مثلاً 5W-30)" }, { name: "brand_name", label: "برند قطعه‌ی فعلی" },
  { name: "status", label: "وضعیت", type: "select", defaultValue: "original", options: [{ value: "original", label: "اصلی خودرو" }, { value: "replaced", label: "تعویض‌شده" }] },
  { name: "installed_km", label: "کارکرد هنگام نصب (km)", type: "number" }, { name: "replaced_at", label: "تاریخ تعویض", type: "date" }, { name: "notes", label: "یادداشت", full: true },
];

/** Parts registered on a vehicle, grouped by category. `editable` is for the owner; workshops get a read-only view. */
export function VehiclePartsList({ parts, vehicleId, editable, marketBase, onChange }:
  { parts: any[]; vehicleId?: number | string; editable?: boolean; marketBase: string; onChange?: () => void }) {
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [edit, setEdit] = useState<any | null>(null);
  const [adding, setAdding] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const shown = useMemo(() => parts.filter((p) => (!cat || p.category === cat) && (!q || `${p.name} ${p.oem_number} ${p.brand_name}`.toLowerCase().includes(q.toLowerCase()))), [parts, q, cat]);
  const groups = useMemo(() => PART_CATEGORIES.map(([k, label]) => [k, label, shown.filter((p) => p.category === k)] as const).filter(([, , rows]) => rows.length), [shown]);
  const present = PART_CATEGORIES.filter(([k]) => parts.some((p) => p.category === k));
  const hasSample = parts.some((p) => p.is_sample);
  const market = (p: any) => `${marketBase}?q=${encodeURIComponent(p.oem_number || p.name)}${vehicleId ? `&vehicle=${vehicleId}` : ""}`;

  const sync = async () => {
    setSyncing(true);
    try {
      const r = await post(`/vehicles/${vehicleId}/parts/sync/`);
      toast.success(r.added ? `${formatNumber(r.added)} قطعه‌ی جدید از لیست کارخانه ثبت شد.` : "لیست شما با فهرست کارخانه به‌روز است.");
      onChange?.();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="space-y-4">
      {hasSample && (
        <div className="flex gap-2 rounded-lg border border-warning/40 bg-warning-soft/60 p-3 text-sm" role="note">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden />
          <p>برخی از قطعات از فهرست <b>نمونه</b> هستند و کد فنی ندارند. برای مشخصات دقیق، به دفترچه‌ی خودرو یا تعمیرکار مراجعه کنید.</p>
        </div>
      )}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row">
          <Input aria-label="جستجوی قطعه" placeholder="جستجوی نام، کد یا برند..." value={q} onChange={(e) => setQ(e.target.value)} className="sm:max-w-xs" />
        </div>
        {editable && (
          <div className="flex gap-2">
            <Button variant="outline" size="sm" loading={syncing} onClick={sync}><RefreshCcw /> همگام‌سازی با لیست کارخانه</Button>
            <Button size="sm" onClick={() => setAdding(true)}><Plus /> افزودن قطعه</Button>
          </div>
        )}
      </div>
      {present.length > 1 && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="فیلتر دسته">
          <button type="button" onClick={() => setCat("")} aria-pressed={!cat} className={cn("cursor-pointer rounded-full border px-3 py-1 text-xs", !cat ? "border-primary bg-primary-soft text-primary" : "hover:bg-muted")}>همه ({formatNumber(parts.length)})</button>
          {present.map(([k, label]) => (
            <button type="button" key={k} onClick={() => setCat(k === cat ? "" : k)} aria-pressed={cat === k}
              className={cn("cursor-pointer rounded-full border px-3 py-1 text-xs", cat === k ? "border-primary bg-primary-soft text-primary" : "hover:bg-muted")}>{label}</button>
          ))}
        </div>
      )}
      {parts.length === 0 ? (
        <Card><EmptyState title="قطعه‌ای ثبت نشده" description={editable ? "با وارد کردن شماره شاسی (VIN) هنگام ثبت خودرو، فهرست قطعات کارخانه به‌صورت خودکار ثبت می‌شود؛ یا همگام‌سازی را بزنید." : "مالک خودرو هنوز فهرست قطعات را ثبت نکرده است."} /></Card>
      ) : groups.length === 0 ? <Card><EmptyState title="موردی مطابق جستجو نیست" /></Card> : groups.map(([k, label, rows]) => (
        <Card key={k}>
          <div className="flex items-center justify-between border-b px-4 py-2.5"><h3 className="text-sm font-bold">{label}</h3><span className="text-xs text-muted-foreground">{formatNumber(rows.length)} قطعه</span></div>
          <ul className="divide-y">
            {rows.map((p) => (
              <li key={p.id} className="flex flex-col gap-2 px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="font-semibold">{p.name}{p.quantity > 1 && <span className="mr-1 text-xs font-normal text-muted-foreground">× {formatNumber(p.quantity)}</span>}
                    {p.is_sample && <Badge tone="neutral" className="mr-2">نمونه</Badge>}
                    {p.status === "replaced" && <Badge tone="success" className="mr-2">تعویض‌شده</Badge>}</p>
                  <p className="text-xs text-muted-foreground">
                    {[p.oem_number && <span key="o" className="ltr">OEM: {p.oem_number}</span>, p.attributes, p.brand_name && `برند فعلی: ${p.brand_name}`, p.installed_km != null && `نصب در ${formatKm(p.installed_km)}`, p.replaced_at && `تعویض: ${jDate(p.replaced_at)}`, p.notes]
                      .filter(Boolean).map((x, i) => <span key={i}>{i > 0 && " · "}{x}</span>)}
                  </p>
                </div>
                <div className="flex shrink-0 gap-1.5">
                  <Button asChild size="sm" variant="outline"><Link href={market(p)}><ShoppingCart /> یافتن در بازار</Link></Button>
                  {editable && <>
                    <Button size="icon-sm" variant="ghost" aria-label="ویرایش قطعه" onClick={() => setEdit(p)}><Pencil /></Button>
                    <ConfirmButton variant="ghost" size="icon-sm" title="این قطعه از فهرست خودرو حذف شود؟" confirmText="حذف"
                      onConfirm={async () => { try { await del(`/vehicles/${vehicleId}/parts/${p.id}/`); toast.success("حذف شد."); onChange?.(); } catch (e: any) { toast.error(e.message); throw e; } }}>
                      <Trash2 className="text-destructive" aria-label="حذف" />
                    </ConfirmButton>
                  </>}
                </div>
              </li>
            ))}
          </ul>
        </Card>
      ))}
      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent title="افزودن قطعه" size="lg">
          <FormBuilder fields={PART_FIELDS} onCancel={() => setAdding(false)}
            onSubmit={async (b) => { try { await api(`/vehicles/${vehicleId}/parts/`, { method: "POST", body: cleanPart(b) }); toast.success("قطعه ثبت شد."); setAdding(false); onChange?.(); } catch (e: any) { toast.error(e.message); throw e; } }} />
        </DialogContent>
      </Dialog>
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent title={`ویرایش — ${edit?.name ?? ""}`} size="lg">
          {edit && <FormBuilder fields={PART_FIELDS} initial={edit} onCancel={() => setEdit(null)}
            onSubmit={async (b) => { try { await patch(`/vehicles/${vehicleId}/parts/${edit.id}/`, cleanPart(b)); toast.success("ذخیره شد."); setEdit(null); onChange?.(); } catch (e: any) { toast.error(e.message); throw e; } }} />}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function cleanPart(b: any) {
  return { ...b, quantity: b.quantity || 1, installed_km: b.installed_km ?? null, replaced_at: b.replaced_at || null };
}

export { CAT_LABEL };

/** Summary card of a decoded VIN. */
export function VinDecodeCard({ info }: { info: any }) {
  if (!info) return null;
  if (!info.valid) return <p className="mt-2 text-xs text-destructive" role="alert">{info.errors?.[0]}</p>;
  const found = info.match !== "none";
  return (
    <div className={cn("mt-3 rounded-lg border p-3 text-sm", found ? "border-success/40 bg-success-soft/50" : "bg-muted/40")} role="status">
      {found ? (
        <>
          <p className="font-semibold">خودرو شناسایی شد: {[info.brand?.name, info.model?.name, info.trim?.name].filter(Boolean).join(" · ")}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {[info.model_year && `سال مدل ${toFaDigits(info.model_year)} میلادی`, info.country, info.engine?.name, info.match === "brand" && "مدل از روی این شماره‌ی شاسی مشخص نشد؛ لطفاً مدل را انتخاب کنید."]
              .filter(Boolean).join(" · ")}
          </p>
          {info.parts_count > 0 && <p className="mt-1 text-xs">با ثبت خودرو، <b>{formatNumber(info.parts_count)}</b> قطعه از فهرست کارخانه در پنل شما ثبت می‌شود.</p>}
          {info.notes && <p className="mt-1 text-[11px] text-muted-foreground">{info.notes}</p>}
        </>
      ) : (
        info.external ? (
          <p>سرویس تشخیص شاسی این خودرو را «{[info.external.make, info.external.model, info.external.year].filter(Boolean).join(" ")}» شناخت، اما این مدل هنوز در کاتالوگ ما نیست. مشخصات را دستی وارد کنید.</p>
        ) : <p>این شماره‌ی شاسی در پایگاه داده‌ی ما شناسایی نشد{info.country ? ` (ساخت ${info.country})` : ""}{info.model_year ? `، سال مدل ${toFaDigits(info.model_year)}` : ""}. مشخصات را دستی وارد کنید؛ فهرست قطعات پس از انتخاب مدل ثبت می‌شود.</p>
      )}
    </div>
  );
}
