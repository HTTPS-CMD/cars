"use client";

import { Bell, CheckCheck, LifeBuoy, MessageSquare, Paperclip, Plus, Send } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { FormBuilder } from "@/components/forms/form-builder";
import { MfaSettings } from "@/features/common/mfa-step";
import { EmptyState, ErrorState, LoadingBlock, PageHeader } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable, Pagination } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Switch } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAction, useApi } from "@/hooks/use-api";
import { api, post, put, toFormData } from "@/lib/api";
import { formatNumber, jDateTime, jTime, relativeTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useAuth } from "@/stores/auth";
import type { User } from "@/types";

/* ------------------------------------------------------------------ messages */

export function Messages() {
  const sp = useSearchParams();
  const [active, setActive] = useState<number | null>(sp.get("c") ? Number(sp.get("c")) : null);
  const convs = useApi<any>("/messages/", undefined, { refetchInterval: 15000 });
  const rows: any[] = convs.data?.results ?? [];
  useEffect(() => { if (!active && rows[0]) setActive(rows[0].id); }, [rows, active]);
  const startSupport = async () => {
    const c = await post("/messages/start/", { target: "support", subject: "گفتگو با پشتیبانی", message: "سلام، به راهنمایی نیاز دارم." }).catch((e) => toast.error(e.message));
    if (c) { await convs.refetch(); setActive(c.id); }
  };
  return (
    <div className="grid h-[calc(100vh-11rem)] min-h-[520px] gap-4 md:grid-cols-[300px_1fr]">
      <Card className={cn("flex flex-col overflow-hidden", active && "hidden md:flex")}>
        <div className="flex items-center justify-between border-b p-3"><p className="font-bold">گفتگوها</p><Button size="sm" variant="secondary" onClick={startSupport}><LifeBuoy /> پشتیبانی</Button></div>
        <ul className="flex-1 overflow-y-auto scrollbar-thin">
          {convs.isLoading && <LoadingBlock />}
          {!convs.isLoading && rows.length === 0 && <EmptyState icon={MessageSquare} title="گفتگویی ندارید" description="از صفحه تعمیرگاه یا تأمین‌کننده گفتگو را آغاز کنید." />}
          {rows.map((c) => (
            <li key={c.id}>
              <button onClick={() => setActive(c.id)} className={cn("w-full cursor-pointer border-b p-3 text-right transition-colors hover:bg-muted/60", active === c.id && "bg-primary-soft")}>
                <div className="flex items-center justify-between gap-2"><span className="truncate text-sm font-semibold">{c.title}</span>
                  {c.unread > 0 && <span className="grid h-5 min-w-5 place-items-center rounded-full bg-accent px-1 text-[10px] font-bold text-accent-foreground">{formatNumber(c.unread)}</span>}</div>
                <p className="mt-0.5 truncate text-xs text-muted-foreground">{c.last_message?.body || c.kind_display}</p>
                <p className="text-[11px] text-muted-foreground">{relativeTime(c.last_message_at || c.created_at)}</p>
              </button>
            </li>
          ))}
        </ul>
      </Card>
      {active ? <ChatWindow id={active} onBack={() => setActive(null)} onRead={() => convs.refetch()} /> : (
        <Card className="hidden place-items-center md:grid"><EmptyState icon={MessageSquare} title="گفتگویی انتخاب نشده" /></Card>
      )}
    </div>
  );
}

function ChatWindow({ id, onBack, onRead }: { id: number; onBack: () => void; onRead: () => void }) {
  const conv = useApi<any>(`/messages/${id}/`);
  const msgs = useApi<any[]>(`/messages/${id}/messages/`, undefined, { refetchInterval: 8000 });
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const access = useAuth((s) => s.access);
  const me = useAuth((s) => s.user?.id);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs.data]);
  useEffect(() => { onRead(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!access) return;
    let ws: WebSocket | null = null;
    let cancelled = false;
    try {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      post("/auth/ws-ticket/").then(({ ticket }) => {
        if (cancelled) return;
        ws = new WebSocket(`${process.env.NEXT_PUBLIC_WS_URL || `${proto}://${window.location.host}`}/ws/conversations/${id}/?ticket=${ticket}`);
        ws.onmessage = () => msgs.refetch();
        ws.onerror = () => ws?.close();
      }).catch(() => undefined);
    } catch { /* polling fallback */ }
    return () => { cancelled = true; ws?.close(); };
  }, [id, access]); // eslint-disable-line react-hooks/exhaustive-deps
  const send = async () => {
    if (!text.trim() && !file) return;
    setBusy(true);
    try {
      await api(`/messages/${id}/messages/`, { method: "POST", body: file ? toFormData({ body: text, attachment: file }) : { body: text } });
      setText(""); setFile(null);
      msgs.refetch();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  const receipts = conv.data?.read_receipts ?? {};
  const othersRead = Object.entries(receipts).filter(([uid]) => Number(uid) !== me).map(([, t]) => t as string).filter(Boolean).sort().pop();
  return (
    <Card className="flex flex-col overflow-hidden">
      <div className="flex items-center gap-2 border-b p-3">
        <Button size="sm" variant="ghost" className="md:hidden" onClick={onBack}>→</Button>
        <div><p className="font-bold">{conv.data?.title ?? "..."}</p><p className="text-xs text-muted-foreground">{conv.data?.kind_display}</p></div>
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto bg-muted/30 p-4 scrollbar-thin" aria-live="polite">
        {msgs.isLoading && <LoadingBlock />}
        {msgs.data?.map((m) => (
          <div key={m.id} className={cn("flex", m.is_mine ? "justify-start" : "justify-end")}>
            <div className={cn("max-w-[80%] rounded-2xl px-3.5 py-2 text-sm shadow-sm", m.is_mine ? "rounded-br-sm bg-primary text-primary-foreground" : "rounded-bl-sm bg-card")}>
              {!m.is_mine && <p className="mb-0.5 text-[11px] font-semibold text-primary">{m.sender_name}</p>}
              {m.body && <p className="whitespace-pre-wrap leading-6">{m.body}</p>}
              {m.attachment_url && <a href={m.attachment_url} target="_blank" rel="noreferrer" className="mt-1 flex items-center gap-1 text-xs underline"><Paperclip className="h-3 w-3" />پیوست</a>}
              <p className={cn("mt-1 flex items-center gap-1 text-[10px]", m.is_mine ? "text-white/70" : "text-muted-foreground")}>
                {jTime(m.created_at)}{m.is_mine && othersRead && othersRead >= m.created_at && <CheckCheck className="h-3 w-3" aria-label="خوانده شد" />}
              </p>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <div className="flex items-end gap-2 border-t p-3">
        <label className="grid h-10 w-10 shrink-0 cursor-pointer place-items-center rounded-lg hover:bg-muted" aria-label="پیوست فایل">
          <Paperclip className={cn("h-5 w-5", file && "text-primary")} /><input type="file" className="sr-only" accept="image/*,application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <Textarea className="min-h-10 flex-1 resize-none" rows={1} aria-label="متن پیام" placeholder="پیام خود را بنویسید..." value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
        <Button size="icon" loading={busy} onClick={send} aria-label="ارسال"><Send className="-scale-x-100" /></Button>
      </div>
    </Card>
  );
}

/* ------------------------------------------------------------------ notifications */

export function NotificationsPage() {
  const [page, setPage] = useState(1);
  const [unread, setUnread] = useState(false);
  const q = useApi<any>("/notifications/", { page, is_read: unread ? "false" : undefined });
  const act = useAction({ invalidate: ["/notifications"] });
  const router = useRouter();
  const [perm, setPerm] = useState<string>("default");
  useEffect(() => { if (typeof window !== "undefined" && "Notification" in window) setPerm(Notification.permission); }, []);
  return (
    <>
      <PageHeader title="اعلان‌ها" actions={<>
        {perm === "default" && <Button variant="outline" onClick={() => Notification.requestPermission().then(setPerm)}><Bell /> فعال‌سازی اعلان مرورگر</Button>}
        <Button variant="secondary" onClick={() => act.mutate({ path: "/notifications/read-all/" })}><CheckCheck /> خواندن همه</Button>
      </>} />
      <Card>
        <div className="flex gap-2 border-b p-3">
          <Button size="sm" variant={!unread ? "default" : "ghost"} onClick={() => setUnread(false)}>همه</Button>
          <Button size="sm" variant={unread ? "default" : "ghost"} onClick={() => setUnread(true)}>خوانده‌نشده</Button>
        </div>
        {q.isLoading ? <LoadingBlock /> : !q.data?.results?.length ? <EmptyState icon={Bell} title="اعلانی وجود ندارد" /> : (
          <ul className="divide-y">
            {q.data.results.map((n: any) => (
              <li key={n.id}>
                <button className={cn("flex w-full cursor-pointer items-start gap-3 p-4 text-right hover:bg-muted/50", !n.is_read && "bg-primary-soft/40")}
                  onClick={async () => { if (!n.is_read) await post(`/notifications/${n.id}/read/`); q.refetch(); if (n.url?.startsWith("/")) router.push(n.url); }}>
                  <span className={cn("mt-2 h-2 w-2 shrink-0 rounded-full", n.is_read ? "bg-transparent" : "bg-accent")} />
                  <span className="min-w-0 flex-1"><span className="flex items-center justify-between gap-2"><span className="font-semibold">{n.title}</span><Badge>{n.type_display}</Badge></span>
                    <span className="mt-0.5 block text-sm text-muted-foreground">{n.body}</span><span className="text-xs text-muted-foreground">{jDateTime(n.created_at)}</span></span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {q.data && <Pagination page={page} count={q.data.count} onChange={setPage} />}
      </Card>
    </>
  );
}

/* ------------------------------------------------------------------ settings */

export function AccountSettings() {
  const { setUser } = useAuth();
  const me = useApi<User>("/auth/me/");
  const prefs = useApi<any[]>("/notifications/preferences/");
  const history = useApi<any>("/auth/login-history/");
  const [prefRows, setPrefRows] = useState<any[]>([]);
  useEffect(() => { if (prefs.data) setPrefRows(prefs.data); }, [prefs.data]);
  if (me.isLoading) return <LoadingBlock />;
  if (me.error) return <ErrorState message={(me.error as Error).message} />;
  return (
    <>
      <PageHeader title="حساب کاربری و تنظیمات" />
      <Tabs defaultValue="profile">
        <TabsList><TabsTrigger value="profile">پروفایل</TabsTrigger><TabsTrigger value="security">امنیت</TabsTrigger><TabsTrigger value="notifications">اعلان‌ها</TabsTrigger><TabsTrigger value="history">سابقه ورود</TabsTrigger></TabsList>
        <TabsContent value="profile">
          <Card><CardContent>
            <FormBuilder initial={me.data} fields={[
              { name: "first_name", label: "نام", required: true }, { name: "last_name", label: "نام خانوادگی", required: true },
              { name: "email", label: "ایمیل", type: "email" }, { name: "city", label: "شهر" },
              { name: "national_code", label: "کد ملی", help: me.data?.national_code_masked ? `ثبت‌شده: ${me.data.national_code_masked}` : "به صورت محرمانه نگهداری می‌شود" },
              { name: "avatar", label: "تصویر پروفایل", type: "image" },
            ]} onSubmit={async (body) => { const u = await api<User>("/auth/me/", { method: "PATCH", body }); setUser(u); toast.success("پروفایل به‌روزرسانی شد."); }} />
            <p className="mt-4 text-xs text-muted-foreground">شماره موبایل: <span className="ltr">{me.data?.phone}</span> · کد معرف شما: <span className="ltr font-semibold">{me.data?.referral_code}</span></p>
          </CardContent></Card>
        </TabsContent>
        <TabsContent value="security">
          <Card className="max-w-lg"><CardHeader><CardTitle>تغییر رمز عبور</CardTitle></CardHeader><CardContent>
            <FormBuilder columns={1} submitText="تغییر رمز" fields={[{ name: "current_password", label: "رمز فعلی", type: "password" }, { name: "new_password", label: "رمز جدید", type: "password", required: true, help: "حداقل ۸ کاراکتر شامل حروف و عدد" }]}
              onSubmit={async (b) => { await post("/auth/password/change/", b); toast.success("رمز عبور تغییر کرد."); }} />
          </CardContent></Card>
          <MfaSettings />
        </TabsContent>
        <TabsContent value="notifications">
          <Card>
            <div className="overflow-x-auto"><table className="w-full text-sm">
              <thead><tr className="bg-muted/50 text-xs text-muted-foreground"><th className="p-3 text-right">نوع اعلان</th><th className="p-3">درون‌برنامه</th><th className="p-3">پیامک</th><th className="p-3">ایمیل</th><th className="p-3">مرورگر</th></tr></thead>
              <tbody>{prefRows.map((p, i) => (
                <tr key={p.type} className="border-t"><td className="p-3">{p.type_display}</td>
                  {["in_app", "sms", "email", "push"].map((ch) => (
                    <td key={ch} className="p-3 text-center"><Switch aria-label={`${p.type_display} - ${ch}`} checked={p[ch]} onCheckedChange={(v) => setPrefRows(prefRows.map((r, j) => (j === i ? { ...r, [ch]: v } : r)))} /></td>
                  ))}</tr>
              ))}</tbody>
            </table></div>
            <div className="flex justify-end border-t p-4"><Button onClick={() => put("/notifications/preferences/", prefRows).then(() => toast.success("تنظیمات اعلان ذخیره شد.")).catch((e) => toast.error(e.message))}>ذخیره تنظیمات</Button></div>
          </Card>
        </TabsContent>
        <TabsContent value="history">
          <Card><DataTable loading={history.isLoading} rows={history.data?.results} columns={[
            { key: "created_at", header: "زمان", render: (r: any) => jDateTime(r.created_at) }, { key: "method", header: "روش" },
            { key: "success", header: "نتیجه", render: (r: any) => <StatusBadge status={r.success ? "succeeded" : "failed"} label={r.success ? "موفق" : "ناموفق"} /> },
            { key: "ip_address", header: "IP", render: (r: any) => <span className="ltr">{r.ip_address}</span> }, { key: "user_agent", header: "دستگاه", hideOnMobile: true, render: (r: any) => <span className="line-clamp-1 text-xs">{r.user_agent}</span> },
          ]} /></Card>
        </TabsContent>
      </Tabs>
    </>
  );
}

/* ------------------------------------------------------------------ support */

export function SupportList({ base }: { base: string }) {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  return (
    <>
      <PageHeader title="پشتیبانی و شکایات" description="تیکت ثبت کنید یا از طریق پیام‌ها با پشتیبانی گفتگو کنید." actions={<Button onClick={() => setOpen(true)}><Plus /> تیکت جدید</Button>} />
      <ResourceList endpoint="/support/tickets/" rowHref={(r: any) => `${base}/${r.id}`} columns={[
        { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "subject", header: "موضوع" }, { key: "category_display", header: "دسته" },
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> }, { key: "updated_at", header: "آخرین به‌روزرسانی", render: (r: any) => relativeTime(r.updated_at) },
      ]} empty={<EmptyState icon={LifeBuoy} title="تیکتی ثبت نکرده‌اید" />} />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="ثبت تیکت پشتیبانی" size="lg">
          <FormBuilder fields={[
            { name: "subject", label: "موضوع", required: true, full: true },
            { name: "category", label: "دسته", type: "select", required: true, defaultValue: "general", options: [["general", "عمومی"], ["technical", "فنی"], ["financial", "مالی"], ["complaint", "شکایت"], ["order", "سفارش"], ["repair", "تعمیرات"], ["account", "حساب کاربری"]].map(([value, label]) => ({ value, label })) },
            { name: "priority", label: "اولویت", type: "select", defaultValue: "normal", options: [["low", "کم"], ["normal", "معمولی"], ["high", "زیاد"], ["urgent", "فوری"]].map(([value, label]) => ({ value, label })) },
            { name: "body", label: "شرح مشکل", type: "textarea", required: true },
          ]} onSubmit={async (b) => { const t = await post("/support/tickets/", b); toast.success("تیکت ثبت شد."); setOpen(false); router.push(`${base}/${t.id}`); }} />
        </DialogContent>
      </Dialog>
    </>
  );
}

export function TicketDetail({ id, back, endpoint = "/support/tickets/", staff = false }: { id: string; back: string; endpoint?: string; staff?: boolean }) {
  const q = useApi<any>(`${endpoint}${id}/`);
  const [body, setBody] = useState("");
  const [internal, setInternal] = useState(false);
  const agents = useApi<any[]>(staff ? "/admin/tickets/agents/" : null);
  const act = useAction({ onSuccess: () => { setBody(""); q.refetch(); } });
  if (q.isLoading) return <LoadingBlock />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const t = q.data;
  return (
    <>
      <PageHeader title={t.subject} back={back} description={`تیکت ${t.number} · ${t.category_display} · ${t.user_name}`} actions={<>
        <StatusBadge status={t.status} label={t.status_display} />
        {!staff && t.status !== "closed" && <Button variant="outline" size="sm" onClick={() => act.mutate({ path: `${endpoint}${t.id}/close/` })}>بستن تیکت</Button>}
      </>} />
      {staff && (
        <Card className="mb-4 flex flex-wrap items-center gap-3 p-4">
          <select aria-label="وضعیت" className="h-9 rounded-lg border px-2 text-sm" value={t.status} onChange={(e) => act.mutate({ path: `${endpoint}${t.id}/update_ticket/`, body: { status: e.target.value } })}>
            {[["open", "باز"], ["in_progress", "در حال پیگیری"], ["waiting_user", "در انتظار کاربر"], ["resolved", "حل شده"], ["closed", "بسته"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <select aria-label="اولویت" className="h-9 rounded-lg border px-2 text-sm" value={t.priority} onChange={(e) => act.mutate({ path: `${endpoint}${t.id}/update_ticket/`, body: { priority: e.target.value } })}>
            {[["low", "کم"], ["normal", "معمولی"], ["high", "زیاد"], ["urgent", "فوری"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <select aria-label="ارجاع به" className="h-9 rounded-lg border px-2 text-sm" value={t.assigned_to ?? ""} onChange={(e) => act.mutate({ path: `${endpoint}${t.id}/update_ticket/`, body: { assigned_to: e.target.value } })}>
            <option value="">ارجاع نشده</option>{agents.data?.map((a) => <option key={a.id} value={a.id}>{a.first_name} {a.last_name}</option>)}</select>
        </Card>
      )}
      <Card>
        <ul className="space-y-3 p-4">
          {t.messages.map((m: any) => (
            <li key={m.id} className={cn("rounded-xl border p-4", m.is_internal ? "border-dashed border-warning/40 bg-warning-soft" : m.is_staff ? "bg-primary-soft/50" : "bg-card")}>
              <div className="mb-1 flex justify-between text-xs text-muted-foreground"><span className="font-semibold text-foreground">{m.author_name}{m.is_staff && " (پشتیبانی)"}{m.is_internal && " — یادداشت داخلی"}</span><span>{jDateTime(m.created_at)}</span></div>
              <p className="whitespace-pre-wrap text-sm leading-7">{m.body}</p>
              {m.attachment_url && <a className="text-xs text-primary underline" href={m.attachment_url} target="_blank" rel="noreferrer">پیوست</a>}
            </li>
          ))}
        </ul>
        {t.status !== "closed" && (
          <div className="space-y-2 border-t p-4">
            <Textarea aria-label="پاسخ" placeholder="پاسخ خود را بنویسید..." value={body} onChange={(e) => setBody(e.target.value)} />
            <div className="flex items-center justify-between">
              {staff ? <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={internal} onChange={(e) => setInternal(e.target.checked)} /> یادداشت داخلی (برای کاربر نمایش داده نمی‌شود)</label> : <span />}
              <Button disabled={!body.trim()} loading={act.isPending} onClick={() => act.mutate({ path: `${endpoint}${t.id}/reply/`, body: { body, is_internal: internal } })}><Send className="-scale-x-100" /> ارسال پاسخ</Button>
            </div>
          </div>
        )}
      </Card>
    </>
  );
}

export function ProfileQuick({ href }: { href: string }) {
  return <Link href={href} className="text-sm text-primary hover:underline">ویرایش پروفایل</Link>;
}

