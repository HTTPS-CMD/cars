"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useMemo } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { PhoneInput } from "@/components/ui/phone-input";
import { Label, Switch } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { ApiError } from "@/lib/api";
import { toEnDigits } from "@/lib/format";
import { cn } from "@/lib/utils";
import { JalaliDateInput, JalaliDateTimeInput, TimeInput } from "@/components/ui/jalali-date";

export type Option = { value: string | number; label: string };

export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "number" | "money" | "textarea" | "select" | "switch" | "date" | "datetime" | "time" | "phone" | "file" | "image" | "password" | "multiselect" | "email" | "tags";
  options?: Option[];
  source?: { endpoint: string; label: string | ((r: any) => string); value?: string; params?: Record<string, any> };
  required?: boolean;
  placeholder?: string;
  help?: string;
  full?: boolean;
  min?: number;
  max?: number;
  defaultValue?: any;
  hidden?: (values: any) => boolean;
}

function OptionsSelect({ field, value, onChange, multiple }: { field: FieldDef; value: any; onChange: (v: any) => void; multiple?: boolean }) {
  const src = field.source;
  const { data } = useApi<any>(src?.endpoint ?? null, { page_size: 200, ...(src?.params ?? {}) });
  const options: Option[] = useMemo(() => {
    if (field.options) return field.options;
    const rows = Array.isArray(data) ? data : data?.results ?? [];
    return rows.map((r: any) => ({ value: r[src?.value ?? "id"], label: typeof src?.label === "function" ? src.label(r) : r[src?.label ?? "name"] }));
  }, [data, field.options, src]);
  if (multiple) {
    const arr: any[] = Array.isArray(value) ? value : [];
    return (
      <div className="flex max-h-44 flex-wrap gap-1.5 overflow-y-auto rounded-lg border p-2 scrollbar-thin">
        {options.map((o) => {
          const on = arr.map(String).includes(String(o.value));
          return (
            <button type="button" key={o.value} onClick={() => onChange(on ? arr.filter((x) => String(x) !== String(o.value)) : [...arr, o.value])}
              className={cn("cursor-pointer rounded-full border px-2.5 py-1 text-xs transition-colors", on ? "border-primary bg-primary-soft text-primary" : "hover:bg-muted")}
              aria-pressed={on}>
              {o.label}
            </button>
          );
        })}
        {!options.length && <span className="text-xs text-muted-foreground">گزینه‌ای موجود نیست</span>}
      </div>
    );
  }
  return (
    <NativeSelect id={field.name} value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
      <option value="">{field.placeholder || "انتخاب کنید"}</option>
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </NativeSelect>
  );
}

function buildSchema(fields: FieldDef[]) {
  const shape: Record<string, z.ZodTypeAny> = {};
  for (const f of fields) {
    let s: z.ZodTypeAny = z.any();
    if (f.required && !["switch", "file", "image", "multiselect"].includes(f.type ?? "text")) {
      s = z.any().refine((v) => v !== undefined && v !== null && String(v).trim() !== "", { message: `${f.label} الزامی است.` });
    }
    if (f.type === "phone") {
      s = s.refine((v) => !v || /^09\d{9}$/.test(toEnDigits(String(v))), { message: "شماره موبایل معتبر نیست." });
    }
    shape[f.name] = s;
  }
  return z.object(shape);
}

function normalize(fields: FieldDef[], values: Record<string, any>) {
  const out: Record<string, any> = {};
  let hasFile = false;
  for (const f of fields) {
    if (f.hidden?.(values)) continue;
    let v = values[f.name];
    if (["number", "money"].includes(f.type ?? "")) v = v === "" || v === undefined || v === null ? null : Number(toEnDigits(String(v)).replace(/[,٬]/g, ""));
    if (f.type === "phone" && v) v = toEnDigits(String(v));
    if (f.type === "select" && v === "") v = null;
    if (f.type === "tags") v = typeof v === "string" ? v.split(/[،,]/).map((x) => x.trim()).filter(Boolean) : v ?? [];
    if (f.type === "datetime" && v) v = new Date(v).toISOString();
    if (f.type === "file" || f.type === "image") {
      if (v instanceof File) hasFile = true;
      else continue;
    }
    out[f.name] = v;
  }
  if (!hasFile) return out;
  const fd = new FormData();
  Object.entries(out).forEach(([k, v]) => {
    if (v === null || v === undefined) return;
    if (Array.isArray(v)) v.forEach((x) => fd.append(k, String(x)));
    else fd.append(k, v instanceof Blob ? v : String(v));
  });
  return fd;
}

export function FormBuilder({ fields, initial, onSubmit, submitText = "ذخیره", onCancel, columns = 2 }:
  { fields: FieldDef[]; initial?: Record<string, any>; onSubmit: (body: any) => Promise<unknown>; submitText?: string; onCancel?: () => void; columns?: 1 | 2 }) {
  const defaults = useMemo(() => {
    const d: Record<string, any> = {};
    fields.forEach((f) => {
      let v = initial?.[f.name] ?? f.defaultValue;
      if (f.type === "switch") v = !!v;
      if (f.type === "tags" && Array.isArray(v)) v = v.join("، ");
      if (f.type === "datetime" && v) v = String(v).slice(0, 16);
      if (["file", "image"].includes(f.type ?? "")) v = undefined;
      d[f.name] = v ?? (f.type === "multiselect" ? [] : "");
    });
    return d;
  }, [fields, initial]);
  const form = useForm({ resolver: zodResolver(buildSchema(fields)), defaultValues: defaults });
  useEffect(() => form.reset(defaults), [defaults, form]);
  const values = form.watch();

  const submit = form.handleSubmit(async (vals) => {
    try {
      await onSubmit(normalize(fields, vals));
    } catch (e) {
      if (e instanceof ApiError) {
        Object.entries(e.fieldErrors()).forEach(([k, msg]) => {
          if (fields.some((f) => f.name === k)) form.setError(k, { message: msg });
        });
      }
      throw e;
    }
  });

  return (
    <form onSubmit={(e) => submit(e).catch(() => undefined)} noValidate>
      <div className={cn("grid gap-4", columns === 2 && "sm:grid-cols-2")}>
        {fields.filter((f) => !f.hidden?.(values)).map((f) => {
          const err = form.formState.errors[f.name]?.message as string | undefined;
          const type = f.type ?? "text";
          const describedBy = err ? `${f.name}-error` : f.help ? `${f.name}-help` : undefined;
          return (
            <div key={f.name} className={cn(f.full || type === "textarea" || type === "multiselect" ? "sm:col-span-2" : "", type === "switch" && "flex items-center justify-between gap-3 rounded-lg border p-3")}>
              <Label htmlFor={f.name} className={type === "switch" ? "mb-0" : ""}>
                {f.label}
                {f.required && <span className="text-destructive"> *</span>}
              </Label>
              <Controller control={form.control} name={f.name} render={({ field }) => {
                const common = { id: f.name, "aria-invalid": !!err, "aria-describedby": describedBy, placeholder: f.placeholder };
                switch (type) {
                  case "textarea":
                    return <Textarea {...common} {...field} value={field.value ?? ""} />;
                  case "select":
                    return <OptionsSelect field={f} value={field.value} onChange={field.onChange} />;
                  case "multiselect":
                    return <OptionsSelect field={f} value={field.value} onChange={field.onChange} multiple />;
                  case "switch":
                    return <Switch id={f.name} checked={!!field.value} onCheckedChange={field.onChange} />;
                  case "file":
                  case "image":
                    return <Input {...common} type="file" accept={type === "image" ? "image/jpeg,image/png,image/webp" : "image/jpeg,image/png,image/webp,application/pdf"}
                      onChange={(e) => field.onChange(e.target.files?.[0])} />;
                  case "money":
                  case "number":
                    return (
                      <div className="relative">
                        <Input {...common} inputMode="numeric" dir="ltr" className={cn("text-left", type === "money" && "pl-14")} {...field} value={field.value ?? ""}
                          onChange={(e) => field.onChange(toEnDigits(e.target.value).replace(/[^\d.]/g, ""))} />
                        {type === "money" && <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs text-muted-foreground">تومان</span>}
                      </div>
                    );
                  case "date":
                    return <JalaliDateInput id={f.name} aria-invalid={!!err} aria-describedby={describedBy} placeholder={f.placeholder} value={field.value} onChange={field.onChange} />;
                  case "datetime":
                    return <JalaliDateTimeInput id={f.name} aria-invalid={!!err} aria-describedby={describedBy} placeholder={f.placeholder} value={field.value} onChange={field.onChange} />;
                  case "time":
                    return <TimeInput id={f.name} value={field.value} onChange={field.onChange} />;
                  default:
                    if (type === "phone") return <PhoneInput {...common} value={field.value ?? ""} onChange={field.onChange} />;
                    return <Input {...common} type={{ password: "password", email: "email", phone: "tel" }[type as string] ?? "text"}
                      dir={["phone", "email", "date", "datetime", "time"].includes(type) ? "ltr" : undefined} {...field} value={field.value ?? ""} />;
                }
              }} />
              {err ? <p id={`${f.name}-error`} className="mt-1 text-xs text-destructive">{err}</p>
                : f.help ? <p id={`${f.name}-help`} className="mt-1 text-xs text-muted-foreground">{f.help}</p> : null}
            </div>
          );
        })}
      </div>
      <div className="mt-6 flex justify-end gap-2">
        {onCancel && <Button type="button" variant="ghost" onClick={onCancel}>انصراف</Button>}
        <Button type="submit" loading={form.formState.isSubmitting}>{submitText}</Button>
      </div>
    </form>
  );
}
