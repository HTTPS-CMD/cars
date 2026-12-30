"use client";

import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { ConfirmButton } from "@/components/shared/confirm";
import { Money } from "@/components/shared/misc";
import { ErrorState, PageHeader, StatCard, StatGridSkeleton } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { ResourceList, type ResourceListProps } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { FormBuilder, type FieldDef } from "@/components/forms/form-builder";
import { useApi } from "@/hooks/use-api";
import { api, post } from "@/lib/api";
import { jDate, jDateTime } from "@/lib/format";

/** PageHeader + ResourceList in one call. */
export function ListPage<T extends { id: number }>({ title, description, headerActions, ...list }:
  { title: string; description?: string; headerActions?: ReactNode } & ResourceListProps<T>) {
  return (
    <>
      <PageHeader title={title} description={description} actions={headerActions} />
      <ResourceList<T> {...list} />
    </>
  );
}

export const money = (key: string, header: string) => ({ key, header, render: (r: any) => <Money value={r[key]} /> });
export const date = (key: string, header: string, hideOnMobile = false) => ({ key, header, hideOnMobile, render: (r: any) => jDate(r[key]) });
export const dateTime = (key: string, header: string, hideOnMobile = false) => ({ key, header, hideOnMobile, render: (r: any) => jDateTime(r[key]) });
export const status = (key = "status", display = "status_display", header = "وضعیت") =>
  ({ key, header, render: (r: any) => <StatusBadge status={r[key]} label={r[display]} /> });
export const bool = (key: string, header: string, yes = "فعال", no = "غیرفعال") =>
  ({ key, header, render: (r: any) => <StatusBadge status={r[key] ? "active" : "inactive"} label={r[key] ? yes : no} /> });

export interface StatDef { label: string; value: (d: any) => ReactNode; icon: LucideIcon; tone?: "primary" | "accent" | "success" | "warning" | "danger"; href?: string; hint?: (d: any) => ReactNode }

/** Fetches an endpoint and renders a grid of StatCards. */
export function StatsGrid({ endpoint, params, stats, children }: { endpoint: string; params?: Record<string, any>; stats: StatDef[]; children?: (d: any) => ReactNode }) {
  const q = useApi<any>(endpoint, params);
  if (q.error) return <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} />;
  if (!q.data) return <StatGridSkeleton n={stats.length > 4 ? 8 : 4} />;
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((s) => <StatCard key={s.label} label={s.label} value={s.value(q.data)} icon={s.icon} tone={s.tone} href={s.href} hint={s.hint?.(q.data)} />)}
      </div>
      {children?.(q.data)}
    </div>
  );
}

/** Button that POSTs to an endpoint (optionally after confirmation) and refreshes. */
export function ActionButton({ label, path, body, method = "POST", confirm, reason, variant = "outline", size = "sm", success, onDone, icon, disabled }:
  { label: ReactNode; path: string; body?: any; method?: string; confirm?: string; reason?: "required" | "optional"; variant?: any; size?: any;
    success?: string; onDone?: () => void; icon?: ReactNode; disabled?: boolean }) {
  const [busy, setBusy] = useState(false);
  const run = async (r = "") => {
    setBusy(true);
    try {
      await api(path, { method, body: typeof body === "function" ? body(r) : body });
      toast.success(success ?? "انجام شد.");
      onDone?.();
    } catch (e: any) {
      toast.error(e.message);
      throw e;
    } finally {
      setBusy(false);
    }
  };
  if (confirm || reason) {
    return <ConfirmButton variant={variant} size={size} title={confirm ?? "انجام شود؟"} reason={reason} disabled={disabled} onConfirm={run}>{icon}{label}</ConfirmButton>;
  }
  return <Button variant={variant} size={size} loading={busy} disabled={disabled} onClick={() => run().catch(() => undefined)}>{icon}{label}</Button>;
}

/** Button that opens a dialog with a form; submits to an endpoint. */
export function FormDialogButton({ label, title, fields, path, method = "POST", initial, onDone, variant = "outline", size = "sm", success, transform, icon }:
  { label: ReactNode; title: string; fields: FieldDef[]; path: string; method?: string; initial?: Record<string, any>; onDone?: () => void; variant?: any; size?: any;
    success?: string; transform?: (b: any) => any; icon?: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant={variant} size={size} onClick={() => setOpen(true)}>{icon}{label}</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title={title} size="lg">
          <FormBuilder fields={fields} initial={initial} onCancel={() => setOpen(false)}
            onSubmit={async (b) => {
              try {
                await api(path, { method, body: transform ? transform(b) : b });
                toast.success(success ?? "ذخیره شد.");
                setOpen(false);
                onDone?.();
              } catch (e: any) {
                toast.error(e.message);
                throw e;
              }
            }} />
        </DialogContent>
      </Dialog>
    </>
  );
}

export function LinkButton({ href, children, variant = "outline", size = "sm" }: { href: string; children: ReactNode; variant?: any; size?: any }) {
  return <Button asChild variant={variant} size={size}><Link href={href}>{children}</Link></Button>;
}

export { post };
