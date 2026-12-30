"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { ConfirmButton } from "@/components/shared/confirm";
import { FormBuilder, type FieldDef, type Option } from "@/components/forms/form-builder";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, NativeSelect } from "@/components/ui/input";
import { Card } from "@/components/ui/misc";
import { useApi } from "@/hooks/use-api";
import { api } from "@/lib/api";

import { DataTable, Pagination, type Column } from "./data-table";

export interface FilterDef {
  name: string;
  label: string;
  options: Option[];
}

export interface ResourceListProps<T> {
  endpoint: string;
  columns: Column<T>[];
  params?: Record<string, any>;
  filters?: FilterDef[];
  searchable?: boolean;
  searchPlaceholder?: string;
  rowHref?: (row: T) => string;
  rowActions?: (row: T, refresh: () => void) => ReactNode;
  fields?: FieldDef[];
  editFields?: FieldDef[];
  createTitle?: string;
  editTitle?: string;
  canEdit?: boolean;
  canDelete?: boolean;
  deleteLabel?: string;
  toolbar?: ReactNode;
  title?: string;
  paginated?: boolean;
  empty?: ReactNode;
  transformInitial?: (row: T) => Record<string, any>;
  transformBody?: (body: any) => any;
}

export function ResourceList<T extends { id: number }>(props: ResourceListProps<T>) {
  const { endpoint, columns, params, filters, searchable = true, fields, editFields, canEdit = !!fields, canDelete, toolbar, paginated = true } = props;
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [filterVals, setFilterVals] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState<T | null>(null);
  const [creating, setCreating] = useState(false);
  const qc = useQueryClient();
  const q = useApi<any>(endpoint, { ...params, ...filterVals, search: search || undefined, page: paginated ? page : undefined });
  const rows: T[] = Array.isArray(q.data) ? q.data : q.data?.results ?? [];
  const refresh = () => qc.invalidateQueries({ predicate: (x) => String(x.queryKey[0]).startsWith(endpoint.split("?")[0]) });
  const base = endpoint.split("?")[0];

  const save = async (body: any, id?: number) => {
    const payload = props.transformBody ? props.transformBody(body) : body;
    await api(id ? `${base}${id}/` : base, { method: id ? "PATCH" : "POST", body: payload });
    toast.success(id ? "تغییرات ذخیره شد." : "با موفقیت ایجاد شد.");
    setEditing(null);
    setCreating(false);
    refresh();
  };

  return (
    <Card>
      <div className="flex flex-col gap-3 border-b p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
          {props.title && <h2 className="section-title sm:ml-4">{props.title}</h2>}
          {searchable && (
            <div className="relative w-full sm:max-w-xs">
              <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input className="pr-9" placeholder={props.searchPlaceholder ?? "جستجو..."} aria-label="جستجو" value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
            </div>
          )}
          {filters?.map((f) => (
            <NativeSelect key={f.name} aria-label={f.label} className="sm:w-44" value={filterVals[f.name] ?? ""}
              onChange={(e) => { setFilterVals((s) => ({ ...s, [f.name]: e.target.value })); setPage(1); }}>
              <option value="">{f.label}: همه</option>
              {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </NativeSelect>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          {toolbar}
          {fields && (
            <Button onClick={() => setCreating(true)}>
              <Plus /> {props.createTitle ?? "افزودن"}
            </Button>
          )}
        </div>
      </div>
      <DataTable columns={columns} rows={rows} loading={q.isLoading} error={q.error ? (q.error as Error).message : null} onRetry={() => q.refetch()}
        rowHref={props.rowHref} empty={props.empty}
        actions={(props.rowActions || canEdit || canDelete) ? (row) => (
          <>
            {props.rowActions?.(row, refresh)}
            {canEdit && (editFields ?? fields) && (
              <Button size="icon-sm" variant="ghost" aria-label="ویرایش" onClick={() => setEditing(row)}><Pencil /></Button>
            )}
            {canDelete && (
              <ConfirmButton variant="ghost" size="icon-sm" title={props.deleteLabel ?? "حذف این مورد؟"} confirmText="حذف"
                onConfirm={async () => {
                  try {
                    await api(`${base}${row.id}/`, { method: "DELETE" });
                    toast.success("حذف شد.");
                    refresh();
                  } catch (e: any) {
                    toast.error(e.message);
                    throw e;
                  }
                }}>
                <Trash2 className="text-destructive" aria-label="حذف" />
              </ConfirmButton>
            )}
          </>
        ) : undefined} />
      {paginated && q.data?.count !== undefined && <Pagination page={page} count={q.data.count} onChange={setPage} />}

      <Dialog open={creating} onOpenChange={setCreating}>
        <DialogContent title={props.createTitle ?? "افزودن"} size="lg">
          {fields && <FormBuilder fields={fields} onSubmit={(b) => save(b).catch((e) => { toast.error(e.message); throw e; })} onCancel={() => setCreating(false)} />}
        </DialogContent>
      </Dialog>
      <Dialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent title={props.editTitle ?? "ویرایش"} size="lg">
          {editing && (
            <FormBuilder fields={editFields ?? fields ?? []} initial={props.transformInitial ? props.transformInitial(editing) : (editing as any)}
              onSubmit={(b) => save(b, editing.id).catch((e) => { toast.error(e.message); throw e; })} onCancel={() => setEditing(null)} />
          )}
        </DialogContent>
      </Dialog>
    </Card>
  );
}
