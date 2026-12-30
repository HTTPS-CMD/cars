"use client";

import { CreditCard, Download, Printer, ShoppingCart, Trash2, Wallet as WalletIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmButton } from "@/components/shared/confirm";
import { Money, StarInput } from "@/components/shared/misc";
import { EmptyState, ErrorState, KeyValue, LoadingBlock, PageHeader, StatCard } from "@/components/shared/page";
import { StatusBadge } from "@/components/shared/status";
import { DataTable } from "@/components/tables/data-table";
import { ResourceList } from "@/components/tables/resource-list";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { useAction, useApi } from "@/hooks/use-api";
import { api, post } from "@/lib/api";
import { formatNumber, formatToman, jDate, jDateTime } from "@/lib/format";

export function PayDialog({ target, amount, onPaid, label = "پرداخت" }: { target: Record<string, number>; amount: number; onPaid?: () => void; label?: string }) {
  const [open, setOpen] = useState(false);
  const wallet = useApi<any>(open ? "/finance/wallet/" : null);
  const [busy, setBusy] = useState<string | null>(null);
  const balance = wallet.data?.wallet?.balance ?? 0;
  const payWallet = async () => {
    setBusy("wallet");
    try {
      await post("/finance/payments/wallet/", target);
      toast.success("پرداخت با موفقیت انجام شد.");
      setOpen(false);
      onPaid?.();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(null);
    }
  };
  const payGateway = async () => {
    setBusy("gateway");
    try {
      const res = await post("/finance/payments/start/", target);
      window.location.href = res.redirect_url;
    } catch (e: any) {
      toast.error(e.message);
      setBusy(null);
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button onClick={() => setOpen(true)}><CreditCard /> {label}</Button>
      <DialogContent title="انتخاب روش پرداخت" description={`مبلغ قابل پرداخت: ${formatToman(amount)}`} size="sm">
        <div className="space-y-3">
          <button disabled={balance < amount || !!busy} onClick={payWallet}
            className="flex w-full cursor-pointer items-center justify-between rounded-xl border p-4 text-right transition-colors hover:border-primary disabled:cursor-not-allowed disabled:opacity-60">
            <span className="flex items-center gap-3"><WalletIcon className="h-5 w-5 text-primary" /><span><span className="block font-semibold">کیف پول CARS</span>
              <span className="text-xs text-muted-foreground">موجودی: {formatToman(balance)}</span></span></span>
            {busy === "wallet" ? "..." : balance < amount ? <span className="text-xs text-destructive">موجودی کافی نیست</span> : null}
          </button>
          <button disabled={!!busy} onClick={payGateway} className="flex w-full cursor-pointer items-center gap-3 rounded-xl border p-4 text-right transition-colors hover:border-primary">
            <CreditCard className="h-5 w-5 text-primary" /><span><span className="block font-semibold">درگاه پرداخت اینترنتی</span>
              <span className="text-xs text-muted-foreground">کارت‌های عضو شتاب</span></span>
          </button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function CartPage({ ordersBase, marketBase, asWorkshop }: { ordersBase: string; marketBase: string; asWorkshop?: boolean }) {
  const q = useApi<any>("/orders/cart/");
  const router = useRouter();
  const [shipping, setShipping] = useState({ city: "", address: "", recipient_name: "", recipient_phone: "" });
  const [coupon, setCoupon] = useState("");
  const [couponInfo, setCouponInfo] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const update = async (id: number, quantity: number) => {
    try {
      await api(`/orders/cart/items/${id}/`, { method: "PATCH", body: { quantity } });
      q.refetch();
    } catch (e: any) {
      toast.error(e.message);
    }
  };
  if (q.isLoading) return <LoadingBlock rows={6} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const cart = q.data;
  if (!cart?.groups?.length) {
    return <Card><EmptyState icon={ShoppingCart} title="سبد خرید شما خالی است" action={<Button asChild><Link href={marketBase}>رفتن به بازار قطعات</Link></Button>} /></Card>;
  }
  const hasErrors = cart.groups.some((g: any) => g.items.some((i: any) => i.error));
  const checkCoupon = async () => {
    try {
      setCouponInfo(await post("/promotions/coupons/check/", { code: coupon, amount: cart.grand_total, scope: "orders", supplier: cart.groups[0].supplier.id }));
    } catch (e: any) {
      setCouponInfo(null);
      toast.error(e.message);
    }
  };
  const checkout = async () => {
    if (!shipping.city || !shipping.address) return toast.error("شهر و نشانی تحویل را وارد کنید.");
    setBusy(true);
    try {
      const orders = await post("/orders/checkout/", { shipping, coupon_code: couponInfo ? coupon : "", as_workshop: asWorkshop });
      toast.success(`${formatNumber(orders.length)} سفارش ثبت شد.`);
      router.push(orders.length === 1 ? `${ordersBase}/${orders[0].id}` : ordersBase);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <div className="space-y-4">
        {cart.groups.map((g: any) => (
          <Card key={g.supplier.id}>
            <CardHeader><CardTitle>{g.supplier.name} <span className="text-xs font-normal text-muted-foreground">({g.supplier.city})</span></CardTitle>
              <span className="text-xs text-muted-foreground">سفارش جداگانه برای هر تأمین‌کننده ثبت می‌شود</span></CardHeader>
            <ul className="divide-y">
              {g.items.map((it: any) => (
                <li key={it.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1">
                    <Link href={`${marketBase}/${it.product_id}`} className="font-semibold hover:text-primary">{it.name}</Link>
                    <p className="text-xs text-muted-foreground"><span className="ltr">{it.sku}</span> · موجودی: {formatNumber(it.available)}</p>
                    {it.error && <p className="mt-1 text-xs text-destructive">{it.error}</p>}
                  </div>
                  <Input className="w-20 text-center" aria-label="تعداد" defaultValue={it.quantity} inputMode="numeric"
                    onBlur={(e) => Number(e.target.value) !== it.quantity && update(it.id, Number(e.target.value) || 0)} />
                  <div className="w-36 text-left text-sm"><p className="tabular-nums text-muted-foreground">{formatToman(it.unit_price)}</p><p className="font-bold tabular-nums">{formatToman(it.total)}</p></div>
                  <Button size="icon-sm" variant="ghost" aria-label="حذف" onClick={() => api(`/orders/cart/items/${it.id}/`, { method: "DELETE" }).then(() => q.refetch())}><Trash2 className="text-destructive" /></Button>
                </li>
              ))}
            </ul>
            <div className="flex justify-between border-t px-4 py-3 text-sm"><span>هزینه ارسال: {g.shipping ? formatToman(g.shipping) : "رایگان"}</span><span className="font-bold">جمع: {formatToman(g.total)}</span></div>
          </Card>
        ))}
      </div>
      <Card className="h-fit lg:sticky lg:top-24">
        <CardHeader><CardTitle>اطلاعات تحویل و پرداخت</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div><Label htmlFor="city">شهر *</Label><Input id="city" value={shipping.city} onChange={(e) => setShipping({ ...shipping, city: e.target.value })} /></div>
          <div><Label htmlFor="address">نشانی کامل *</Label><Textarea id="address" value={shipping.address} onChange={(e) => setShipping({ ...shipping, address: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-2">
            <div><Label htmlFor="rname">گیرنده</Label><Input id="rname" value={shipping.recipient_name} onChange={(e) => setShipping({ ...shipping, recipient_name: e.target.value })} /></div>
            <div><Label htmlFor="rphone">موبایل گیرنده</Label><Input id="rphone" dir="ltr" value={shipping.recipient_phone} onChange={(e) => setShipping({ ...shipping, recipient_phone: e.target.value })} /></div>
          </div>
          <div className="flex gap-2"><Input placeholder="کد تخفیف" aria-label="کد تخفیف" dir="ltr" value={coupon} onChange={(e) => setCoupon(e.target.value)} /><Button variant="outline" onClick={checkCoupon} disabled={!coupon}>اعمال</Button></div>
          {couponInfo && <p className="text-sm text-success">{couponInfo.title}: {formatToman(couponInfo.discount)} تخفیف</p>}
          <div className="space-y-1 border-t pt-3 text-sm">
            <p className="flex justify-between"><span>جمع کل</span><span className="tabular-nums">{formatToman(cart.grand_total)}</span></p>
            {couponInfo && <p className="flex justify-between text-success"><span>تخفیف</span><span className="tabular-nums">−{formatToman(couponInfo.discount)}</span></p>}
            <p className="flex justify-between text-base font-bold"><span>قابل پرداخت</span><span className="tabular-nums">{formatToman(cart.grand_total - (couponInfo?.discount ?? 0))}</span></p>
          </div>
          <Button className="w-full" size="lg" loading={busy} disabled={hasErrors} onClick={checkout}>ثبت سفارش</Button>
          <p className="text-xs text-muted-foreground">قیمت نهایی توسط سرور محاسبه و پس از ثبت، موجودی برای شما رزرو می‌شود. پرداخت از صفحه سفارش انجام می‌شود.</p>
        </CardContent>
      </Card>
    </div>
  );
}

export function BuyerOrders({ base, params }: { base: string; params?: Record<string, any> }) {
  return (
    <ResourceList endpoint="/orders/" params={params} rowHref={(r: any) => `${base}/${r.id}`} searchPlaceholder="شماره سفارش..."
      filters={[{ name: "status", label: "وضعیت", options: [["awaiting_confirmation", "در انتظار تأیید"], ["confirmed", "تأیید شده"], ["shipped", "ارسال شده"], ["delivered", "تحویل شده"], ["cancelled", "لغو شده"]].map(([value, label]) => ({ value, label })) }]}
      columns={[
        { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> },
        { key: "supplier_name", header: "تأمین‌کننده" },
        { key: "items_count", header: "اقلام", render: (r: any) => formatNumber(r.items_count) },
        { key: "total", header: "مبلغ", render: (r: any) => <Money value={r.total} /> },
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        { key: "payment_status", header: "پرداخت", render: (r: any) => <StatusBadge status={r.payment_status} label={r.payment_status_display} /> },
        { key: "created_at", header: "تاریخ", render: (r: any) => jDate(r.created_at) },
      ]} />
  );
}

export function OrderTimeline({ history }: { history: any[] }) {
  return (
    <ol className="relative space-y-4 border-r-2 border-dashed pr-5">
      {history.map((h, i) => (
        <li key={i} className="relative">
          <span className="absolute -right-[27px] top-1 h-3 w-3 rounded-full border-2 border-card bg-primary" />
          <p className="text-sm font-semibold"><StatusBadge status={h.to_status} label={h.note || h.to_status} /></p>
          <p className="mt-0.5 text-xs text-muted-foreground">{jDateTime(h.created_at)}{h.changed_by_name && ` · ${h.changed_by_name}`}</p>
        </li>
      ))}
    </ol>
  );
}

export function BuyerOrderDetail({ id, base, reviewable = true }: { id: string; base: string; reviewable?: boolean }) {
  const q = useApi<any>(`/orders/${id}/`);
  const act = useAction({ invalidate: ["/orders"], onSuccess: () => q.refetch() });
  const [ret, setRet] = useState<{ item?: any; qty: number; reason: string }>({ qty: 1, reason: "" });
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const o = q.data;
  return (
    <>
      <PageHeader title={`سفارش ${o.number}`} back={base} description={`${o.supplier_name} · ${jDateTime(o.created_at)}`}
        actions={<>
          <StatusBadge status={o.status} label={o.status_display} />
          {o.payment_status === "unpaid" && !["cancelled"].includes(o.status) && <PayDialog target={{ order: o.id }} amount={o.total} onPaid={() => q.refetch()} />}
          {["awaiting_confirmation", "confirmed"].includes(o.status) && (
            <ConfirmButton variant="outline" title="لغو سفارش؟" reason="optional" onConfirm={(r) => act.mutateAsync({ path: `/orders/${o.id}/cancel/`, body: { reason: r } })}>لغو سفارش</ConfirmButton>
          )}
          {["shipped", "in_transit"].includes(o.status) && <Button onClick={() => act.mutate({ path: `/orders/${o.id}/confirm-received/` })}>تأیید دریافت</Button>}
          {["delivered", "cancelled"].includes(o.status) && <Button variant="outline" onClick={() => act.mutate({ path: `/orders/${o.id}/reorder/`, body: { as_workshop: !!o.buyer_workshop } })}>سفارش مجدد</Button>}
        </>} />
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="space-y-6">
          <Card>
            <CardHeader><CardTitle>اقلام سفارش</CardTitle></CardHeader>
            <DataTable rows={o.items} columns={[
              { key: "product_name", header: "کالا" },
              { key: "quantity", header: "تعداد", render: (r: any) => `${formatNumber(r.quantity)}${r.shipped_quantity ? ` (ارسال‌شده ${formatNumber(r.shipped_quantity)})` : ""}` },
              { key: "unit_price", header: "قیمت واحد", render: (r: any) => <Money value={r.unit_price} /> },
              { key: "total", header: "جمع", render: (r: any) => <Money value={r.total} strong /> },
            ]} actions={o.status === "delivered" ? (r: any) => <Button size="sm" variant="ghost" onClick={() => setRet({ item: r, qty: 1, reason: "" })}>درخواست مرجوعی</Button> : undefined} />
            <div className="space-y-1 border-t p-4 text-sm">
              <p className="flex justify-between"><span>جمع اقلام</span><Money value={o.subtotal} /></p>
              {o.discount > 0 && <p className="flex justify-between text-success"><span>تخفیف</span><span>−{formatToman(o.discount)}</span></p>}
              <p className="flex justify-between"><span>ارسال</span><Money value={o.shipping_cost} /></p>
              {o.tax_amount > 0 && <p className="flex justify-between"><span>مالیات</span><Money value={o.tax_amount} /></p>}
              <p className="flex justify-between text-base font-bold"><span>مبلغ کل</span><Money value={o.total} /></p>
            </div>
          </Card>
          {o.shipments?.length > 0 && (
            <Card><CardHeader><CardTitle>ارسال‌ها</CardTitle></CardHeader><CardContent className="space-y-3">
              {o.shipments.map((s: any) => (
                <div key={s.id} className="rounded-lg border p-3 text-sm"><div className="flex justify-between"><span className="font-semibold">{s.carrier}</span><StatusBadge status={s.status} label={s.status_display} /></div>
                  <p className="text-xs text-muted-foreground">کد رهگیری: <span className="ltr">{s.tracking_number || "—"}</span> · {jDateTime(s.shipped_at)}</p></div>
              ))}
            </CardContent></Card>
          )}
          {o.returns?.length > 0 && (
            <Card><CardHeader><CardTitle>مرجوعی‌ها</CardTitle></CardHeader>
              <DataTable rows={o.returns} columns={[{ key: "product_name", header: "کالا" }, { key: "quantity", header: "تعداد" }, { key: "reason", header: "دلیل" },
                { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> }]} /></Card>
          )}
        </div>
        <div className="space-y-6">
          <Card><CardHeader><CardTitle>جزئیات</CardTitle></CardHeader><CardContent>
            <KeyValue cols={1} items={[["پرداخت", <StatusBadge key="p" status={o.payment_status} label={o.payment_status_display} />], ["شهر", o.shipping_city], ["نشانی", o.shipping_address],
              ["گیرنده", o.recipient_name], ["فاکتور", o.invoice ? o.invoice.number : "پس از تأیید صادر می‌شود"], ...(o.rejection_reason ? [["دلیل رد", o.rejection_reason] as [string, string]] : [])]} />
          </CardContent></Card>
          <Card><CardHeader><CardTitle>روند سفارش</CardTitle></CardHeader><CardContent><OrderTimeline history={o.history} /></CardContent></Card>
          {reviewable && o.status === "delivered" && !o.has_review && <ReviewBox target={{ order: o.id }} onDone={() => q.refetch()} />}
        </div>
      </div>
      <Dialog open={!!ret.item} onOpenChange={(v) => !v && setRet({ qty: 1, reason: "" })}>
        <DialogContent title="درخواست مرجوعی" description={ret.item?.product_name} size="sm">
          <div className="space-y-3">
            <div><Label htmlFor="rq">تعداد</Label><Input id="rq" value={ret.qty} inputMode="numeric" onChange={(e) => setRet({ ...ret, qty: Number(e.target.value) || 1 })} /></div>
            <div><Label htmlFor="rr">دلیل *</Label><Textarea id="rr" value={ret.reason} onChange={(e) => setRet({ ...ret, reason: e.target.value })} /></div>
          </div>
          <DialogFooter><Button disabled={!ret.reason} loading={act.isPending} onClick={() => act.mutate({ path: `/orders/${o.id}/return/`, body: { order_item: ret.item.id, quantity: ret.qty, reason: ret.reason } },
            { onSuccess: () => { setRet({ qty: 1, reason: "" }); toast.success("درخواست مرجوعی ثبت شد."); } })}>ثبت درخواست</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export function ReviewBox({ target, onDone }: { target: Record<string, number>; onDone?: () => void }) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const act = useAction({ success: "نظر شما ثبت شد. ممنون!", onSuccess: () => onDone?.() });
  return (
    <Card><CardHeader><CardTitle>ثبت نظر و امتیاز</CardTitle></CardHeader><CardContent className="space-y-3">
      <StarInput value={rating} onChange={setRating} />
      <Textarea aria-label="متن نظر" placeholder="تجربه خود را بنویسید..." value={comment} onChange={(e) => setComment(e.target.value)} />
      <Button className="w-full" loading={act.isPending} onClick={() => act.mutate({ path: "/reviews/", body: { ...target, rating, comment } })}>ثبت نظر</Button>
    </CardContent></Card>
  );
}

export function InvoiceList({ base, endpoint = "/finance/invoices/" }: { base: string; endpoint?: string }) {
  return (
    <ResourceList endpoint={endpoint} rowHref={(r: any) => `${base}/${r.id}`} searchPlaceholder="شماره فاکتور..."
      filters={[{ name: "status", label: "وضعیت", options: [{ value: "issued", label: "صادر شده" }, { value: "partially_paid", label: "پرداخت ناقص" }, { value: "paid", label: "پرداخت شده" }, { value: "void", label: "باطل" }] }]}
      columns={[
        { key: "number", header: "شماره فاکتور", render: (r: any) => <span className="ltr">{r.number}</span> },
        { key: "kind_display", header: "نوع" },
        { key: "issuer_name", header: "صادرکننده" },
        { key: "customer_name", header: "مشتری", hideOnMobile: true },
        { key: "total", header: "مبلغ", render: (r: any) => <Money value={r.total} /> },
        { key: "balance_due", header: "مانده", render: (r: any) => <Money value={r.balance_due} /> },
        { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        { key: "issued_at", header: "تاریخ", render: (r: any) => jDate(r.issued_at) },
      ]} />
  );
}

export function InvoiceDetail({ id, back, endpoint = "/finance/invoices/", canPay = true, canRecord = false }: { id: string; back: string; endpoint?: string; canPay?: boolean; canRecord?: boolean }) {
  const q = useApi<any>(`${endpoint}${id}/`);
  const [rec, setRec] = useState({ amount: "", method: "cash" });
  const act = useAction({ success: "پرداخت ثبت شد.", onSuccess: () => q.refetch() });
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const inv = q.data;
  return (
    <>
      <PageHeader title={`فاکتور ${inv.number}`} back={back} actions={<>
        <Button variant="outline" onClick={() => window.print()}><Printer /> چاپ</Button>
        {canPay && inv.balance_due > 0 && inv.status !== "void" && <PayDialog target={{ invoice: inv.id }} amount={inv.balance_due} onPaid={() => q.refetch()} />}
      </>} />
      <Card className="mx-auto max-w-4xl print:shadow-none">
        <CardContent className="space-y-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row">
            <div><p className="text-xs text-muted-foreground">صادرکننده</p><p className="text-lg font-bold">{inv.issuer_name}</p><p className="text-sm text-muted-foreground">{inv.kind_display}{inv.is_preliminary && " (پیش‌فاکتور)"}</p></div>
            <div className="text-sm sm:text-left"><p>شماره: <span className="ltr font-semibold">{inv.number}</span></p><p>تاریخ صدور: {jDate(inv.issued_at)}</p>{inv.due_date && <p>سررسید: {jDate(inv.due_date)}</p>}
              <div className="mt-1"><StatusBadge status={inv.status} label={inv.status_display} /></div></div>
          </div>
          <KeyValue items={[["مشتری", inv.customer_name], ["موبایل", <span className="ltr" key="p">{inv.customer_phone}</span>], ...(inv.vehicle_name ? [["خودرو", inv.vehicle_name] as [string, string]] : []),
            ...(inv.repair_number ? [["سفارش تعمیر", inv.repair_number] as [string, string]] : []), ...(inv.order_number ? [["سفارش خرید", inv.order_number] as [string, string]] : [])]} />
          <div className="overflow-x-auto"><table className="w-full text-sm">
            <thead><tr className="border-b bg-muted/50 text-xs text-muted-foreground"><th className="p-2 text-right">#</th><th className="p-2 text-right">شرح</th><th className="p-2">تعداد</th><th className="p-2 text-left">مبلغ واحد</th><th className="p-2 text-left">تخفیف</th><th className="p-2 text-left">جمع</th></tr></thead>
            <tbody>{inv.items.map((it: any, i: number) => (
              <tr key={it.id} className="border-b"><td className="p-2">{formatNumber(i + 1)}</td><td className="p-2">{it.description}</td><td className="p-2 text-center tabular-nums">{formatNumber(Number(it.quantity))}</td>
                <td className="p-2 text-left tabular-nums">{formatToman(it.unit_price, false)}</td><td className="p-2 text-left tabular-nums">{it.discount ? formatToman(it.discount, false) : "—"}</td><td className="p-2 text-left font-semibold tabular-nums">{formatToman(it.total, false)}</td></tr>
            ))}</tbody>
          </table></div>
          <div className="mr-auto max-w-xs space-y-1 text-sm">
            <p className="flex justify-between"><span>جمع</span><Money value={inv.subtotal} /></p>
            {inv.discount > 0 && <p className="flex justify-between"><span>تخفیف</span><Money value={inv.discount} /></p>}
            {inv.shipping > 0 && <p className="flex justify-between"><span>ارسال</span><Money value={inv.shipping} /></p>}
            {inv.tax > 0 && <p className="flex justify-between"><span>مالیات</span><Money value={inv.tax} /></p>}
            <p className="flex justify-between border-t pt-1 text-base font-bold"><span>مبلغ کل</span><Money value={inv.total} /></p>
            <p className="flex justify-between text-success"><span>پرداخت‌شده</span><Money value={inv.paid_amount} /></p>
            <p className="flex justify-between font-semibold"><span>مانده</span><Money value={inv.balance_due} /></p>
          </div>
          {inv.payments?.length > 0 && (
            <div><p className="mb-2 text-sm font-bold">پرداخت‌ها</p><ul className="space-y-1 text-sm">{inv.payments.map((p: any) => (
              <li key={p.id} className="flex justify-between rounded-lg bg-muted/50 px-3 py-2"><span>{p.method} · <span className="ltr">{p.ref_id}</span></span><span className="tabular-nums">{formatToman(p.amount)} · {jDate(p.paid_at)}</span></li>
            ))}</ul></div>
          )}
          {inv.notes && <p className="whitespace-pre-line text-xs text-muted-foreground">{inv.notes}</p>}
          {canRecord && inv.balance_due > 0 && (
            <div className="flex flex-col gap-2 rounded-lg border border-dashed p-4 sm:flex-row sm:items-end no-print">
              <div className="flex-1"><Label htmlFor="ra">ثبت دریافت حضوری (تومان)</Label><Input id="ra" inputMode="numeric" dir="ltr" value={rec.amount} onChange={(e) => setRec({ ...rec, amount: e.target.value.replace(/\D/g, "") })} /></div>
              <select aria-label="روش" className="h-10 rounded-lg border px-3 text-sm" value={rec.method} onChange={(e) => setRec({ ...rec, method: e.target.value })}>
                <option value="cash">نقدی</option><option value="card_pos">کارتخوان</option><option value="bank_transfer">انتقال بانکی</option></select>
              <Button loading={act.isPending} onClick={() => act.mutate({ path: `${endpoint}${inv.id}/record-payment/`, body: { amount: Number(rec.amount), method: rec.method } })}>ثبت دریافت</Button>
            </div>
          )}
        </CardContent>
      </Card>
    </>
  );
}

export function WalletPanel() {
  const q = useApi<any>("/finance/wallet/");
  const payments = useApi<any>("/finance/payments/");
  const refunds = useApi<any>("/finance/refunds/");
  const [amount, setAmount] = useState("500000");
  const [busy, setBusy] = useState(false);
  const topup = async () => {
    setBusy(true);
    try {
      const res = await post("/finance/payments/start/", { topup_amount: Number(amount) });
      window.location.href = res.redirect_url;
    } catch (e: any) {
      toast.error(e.message);
      setBusy(false);
    }
  };
  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-[1fr_1fr]">
        <Card className="bg-gradient-to-l from-primary to-ink p-6 text-white">
          <p className="text-sm text-white/70">موجودی کیف پول</p>
          <p className="mt-2 text-3xl font-black tabular-nums">{q.data ? formatToman(q.data.wallet.balance) : "..."}</p>
          <p className="mt-4 text-xs text-white/60">بازپرداخت‌ها و پاداش‌ها به این کیف پول واریز می‌شود.</p>
        </Card>
        <Card className="p-6">
          <p className="mb-3 font-bold">افزایش موجودی</p>
          <div className="flex flex-wrap gap-2">{[200000, 500000, 1000000, 5000000].map((v) => (
            <button key={v} onClick={() => setAmount(String(v))} className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm ${amount === String(v) ? "border-primary bg-primary-soft text-primary" : ""}`}>{formatToman(v)}</button>))}</div>
          <div className="mt-3 flex gap-2"><Input aria-label="مبلغ دلخواه" inputMode="numeric" dir="ltr" value={amount} onChange={(e) => setAmount(e.target.value.replace(/\D/g, ""))} /><Button loading={busy} onClick={topup}>پرداخت</Button></div>
        </Card>
      </div>
      <Card><CardHeader><CardTitle>گردش کیف پول</CardTitle></CardHeader>
        <DataTable loading={q.isLoading} rows={q.data?.transactions} columns={[
          { key: "created_at", header: "تاریخ", render: (r: any) => jDateTime(r.created_at) },
          { key: "reason_display", header: "شرح", render: (r: any) => r.description || r.reason_display },
          { key: "amount", header: "مبلغ", render: (r: any) => <span className={r.kind === "credit" ? "text-success" : "text-destructive"}>{r.kind === "credit" ? "+" : "−"}{formatToman(r.amount)}</span> },
          { key: "balance_after", header: "مانده", render: (r: any) => <Money value={r.balance_after} /> },
        ]} empty={<EmptyState title="تراکنشی ثبت نشده است" />} /></Card>
      <Card><CardHeader><CardTitle>تاریخچه پرداخت‌ها</CardTitle></CardHeader>
        <DataTable loading={payments.isLoading} rows={payments.data?.results} columns={[
          { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> },
          { key: "purpose_display", header: "بابت" }, { key: "method_display", header: "روش" },
          { key: "amount", header: "مبلغ", render: (r: any) => <Money value={r.amount} /> },
          { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
          { key: "created_at", header: "تاریخ", render: (r: any) => jDateTime(r.created_at) },
        ]} actions={(r: any) => r.status === "succeeded" && r.purpose !== "wallet_topup" ? <RefundButton payment={r} onDone={() => refunds.refetch()} /> : null} /></Card>
      <Card><CardHeader><CardTitle>درخواست‌های بازپرداخت</CardTitle></CardHeader>
        <DataTable loading={refunds.isLoading} rows={refunds.data?.results} columns={[
          { key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> }, { key: "payment_number", header: "پرداخت" },
          { key: "amount", header: "مبلغ", render: (r: any) => <Money value={r.amount} /> }, { key: "reason", header: "دلیل" },
          { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> },
        ]} empty={<EmptyState title="درخواست بازپرداختی ندارید" />} /></Card>
    </div>
  );
}

function RefundButton({ payment, onDone }: { payment: any; onDone: () => void }) {
  return (
    <ConfirmButton variant="ghost" title="درخواست بازپرداخت" description={`پرداخت ${payment.number} — ${formatToman(payment.amount - payment.refunded_amount)} قابل استرداد`} reason="required"
      reasonLabel="دلیل درخواست" onConfirm={async (reason) => {
        try {
          await post("/finance/refunds/", { payment: payment.id, amount: payment.amount - payment.refunded_amount, reason });
          toast.success("درخواست بازپرداخت ثبت شد و پس از بررسی انجام می‌شود.");
          onDone();
        } catch (e: any) {
          toast.error(e.message);
          throw e;
        }
      }}>بازپرداخت</ConfirmButton>
  );
}

export function BusinessWallet({ kind }: { kind: "workshop" | "supplier" }) {
  const q = useApi<any>(`/finance/wallet/${kind}/`);
  const act = useAction({ success: "درخواست تسویه ثبت شد.", onSuccess: () => q.refetch() });
  const [amount, setAmount] = useState("");
  if (q.isLoading) return <LoadingBlock />;
  if (q.error) return <ErrorState message={(q.error as Error).message} />;
  const d = q.data;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="موجودی قابل تسویه" value={formatToman(d.wallet.balance)} icon={WalletIcon} />
        <StatCard label="تسویه‌های در جریان" value={formatToman(d.settlements.filter((s: any) => ["pending", "processing"].includes(s.status)).reduce((a: number, s: any) => a + s.amount, 0))} tone="warning" icon={Download} />
        <Card className="p-4"><p className="mb-2 text-sm font-semibold">درخواست تسویه</p><div className="flex gap-2">
          <Input aria-label="مبلغ تسویه" placeholder="کل موجودی" inputMode="numeric" dir="ltr" value={amount} onChange={(e) => setAmount(e.target.value.replace(/\D/g, ""))} />
          <Button loading={act.isPending} disabled={!d.wallet.balance} onClick={() => act.mutate({ path: `/finance/wallet/${kind}/`, body: { amount: amount ? Number(amount) : undefined } })}>ثبت</Button></div></Card>
      </div>
      <Card><CardHeader><CardTitle>تسویه‌ها</CardTitle></CardHeader>
        <DataTable rows={d.settlements} columns={[{ key: "number", header: "شماره", render: (r: any) => <span className="ltr">{r.number}</span> },
          { key: "amount", header: "مبلغ", render: (r: any) => <Money value={r.amount} /> }, { key: "iban_masked", header: "شبا", render: (r: any) => <span className="ltr">{r.iban_masked || "—"}</span> },
          { key: "bank_reference", header: "پیگیری بانکی", render: (r: any) => r.bank_reference || "—" },
          { key: "status", header: "وضعیت", render: (r: any) => <StatusBadge status={r.status} label={r.status_display} /> }, { key: "created_at", header: "تاریخ", render: (r: any) => jDate(r.created_at) }]}
          empty={<EmptyState title="تسویه‌ای ثبت نشده است" />} /></Card>
      <Card><CardHeader><CardTitle>گردش حساب</CardTitle></CardHeader>
        <DataTable rows={d.transactions} columns={[{ key: "created_at", header: "تاریخ", render: (r: any) => jDateTime(r.created_at) }, { key: "description", header: "شرح", render: (r: any) => r.description || r.reason_display },
          { key: "amount", header: "مبلغ", render: (r: any) => <span className={r.kind === "credit" ? "text-success" : "text-destructive"}>{r.kind === "credit" ? "+" : "−"}{formatToman(r.amount)}</span> },
          { key: "balance_after", header: "مانده", render: (r: any) => <Money value={r.balance_after} /> }]} empty={<EmptyState title="گردشی ثبت نشده است" />} /></Card>
    </div>
  );
}
