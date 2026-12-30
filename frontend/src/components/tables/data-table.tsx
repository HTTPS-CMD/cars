"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { EmptyState, ErrorState, LoadingBlock } from "@/components/shared/page";
import { cn } from "@/lib/utils";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  className?: string;
  hideOnMobile?: boolean;
}

export function DataTable<T extends { id?: number | string }>({ columns, rows, loading, error, onRetry, rowHref, actions, empty, dense }:
  { columns: Column<T>[]; rows?: T[]; loading?: boolean; error?: string | null; onRetry?: () => void; rowHref?: (row: T) => string;
    actions?: (row: T) => ReactNode; empty?: ReactNode; dense?: boolean }) {
  if (loading) return <LoadingBlock />;
  if (error) return <ErrorState message={error} onRetry={onRetry} />;
  if (!rows || rows.length === 0) return <>{empty ?? <EmptyState title="موردی یافت نشد" description="هنوز داده‌ای برای نمایش وجود ندارد." />}</>;
  const cell = (row: T, c: Column<T>) => (c.render ? c.render(row) : ((row as any)[c.key] ?? "—"));
  return (
    <>
      {/* desktop table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b bg-muted/50 text-right text-xs text-muted-foreground">
              {columns.map((c) => <th key={c.key} scope="col" className={cn("whitespace-nowrap px-4 py-3 font-semibold", c.className)}>{c.header}</th>)}
              {actions && <th className="px-4 py-3"><span className="sr-only">عملیات</span></th>}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={(row.id as any) ?? i} className="border-b transition-colors last:border-0 hover:bg-muted/40">
                {columns.map((c, ci) => (
                  <td key={c.key} className={cn("px-4 align-middle", dense ? "py-2" : "py-3", c.className)}>
                    {ci === 0 && rowHref ? <Link href={rowHref(row)} className="font-semibold text-primary hover:underline">{cell(row, c)}</Link> : cell(row, c)}
                  </td>
                ))}
                {actions && <td className="px-4 py-2 text-left"><div className="flex justify-end gap-1.5">{actions(row)}</div></td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {/* mobile cards */}
      <ul className="divide-y md:hidden">
        {rows.map((row, i) => (
          <li key={(row.id as any) ?? i} className="space-y-1.5 p-4">
            {columns.filter((c) => !c.hideOnMobile).map((c, ci) => (
              <div key={c.key} className="flex items-start justify-between gap-3 text-sm">
                <span className="shrink-0 text-xs text-muted-foreground">{c.header}</span>
                <span className="min-w-0 text-left">
                  {ci === 0 && rowHref ? <Link href={rowHref(row)} className="font-semibold text-primary">{cell(row, c)}</Link> : cell(row, c)}
                </span>
              </div>
            ))}
            {actions && <div className="flex flex-wrap justify-end gap-1.5 pt-1">{actions(row)}</div>}
          </li>
        ))}
      </ul>
    </>
  );
}

export function Pagination({ page, count, pageSize = 20, onChange }: { page: number; count: number; pageSize?: number; onChange: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  const fa = (n: number) => n.toLocaleString("fa-IR");
  return (
    <nav className="flex items-center justify-between border-t px-4 py-3 text-sm" aria-label="صفحه‌بندی">
      <span className="text-muted-foreground">{fa(count)} مورد — صفحه {fa(page)} از {fa(pages)}</span>
      <div className="flex gap-1">
        <button className="cursor-pointer rounded-md border px-3 py-1.5 hover:bg-muted disabled:opacity-40" disabled={page <= 1} onClick={() => onChange(page - 1)}>قبلی</button>
        <button className="cursor-pointer rounded-md border px-3 py-1.5 hover:bg-muted disabled:opacity-40" disabled={page >= pages} onClick={() => onChange(page + 1)}>بعدی</button>
      </div>
    </nav>
  );
}
