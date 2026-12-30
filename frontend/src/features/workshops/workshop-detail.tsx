"use client";

import { CalendarCheck, CheckCircle2, Clock, Heart, Home, MapPin, MessageSquare, Phone, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { DirectionsLinks, MapView } from "@/components/maps/map-view";
import { Rating } from "@/components/shared/misc";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/shared/page";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, Card, CardContent, CardHeader, CardTitle, Label } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatNumber, formatToman, isoDate, jDate, jDateLong, jTime, WEEKDAY_ORDER, WEEKDAYS } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useAuth } from "@/stores/auth";

function nextDays(n: number) {
  const out: Date[] = [];
  const d = new Date();
  for (let i = 0; i < n; i++) out.push(new Date(d.getTime() + i * 86400000));
  return out;
}

export function BookingWidget({ workshop, appointmentsBase = "/customer/appointments" }: { workshop: any; appointmentsBase?: string }) {
  const { user } = useAuth();
  const router = useRouter();
  const vehicles = useApi<any>(user ? "/vehicles/" : null);
  const [vehicle, setVehicle] = useState<string>("");
  const [service, setService] = useState<string>(workshop.services?.[0]?.id ? String(workshop.services[0].id) : "");
  const [branch, setBranch] = useState<string>(String(workshop.branches?.[0]?.id ?? ""));
  const [day, setDay] = useState<string>(isoDate());
  const [slot, setSlot] = useState<string>("");
  const [notes, setNotes] = useState("");
  const [atHome, setAtHome] = useState(false);
  const [address, setAddress] = useState("");
  const [done, setDone] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const slots = useApi<any>(branch ? `/workshops/${encodeURIComponent(workshop.slug)}/slots/` : null, { branch, date: day, service });
  const selectedService = workshop.services?.find((s: any) => String(s.id) === service);
  const vehicleRows: any[] = vehicles.data?.results ?? [];

  if (!user) {
    return (
      <div className="space-y-3 text-center">
        <p className="text-sm text-muted-foreground">برای رزرو نوبت ابتدا وارد حساب کاربری شوید.</p>
        <Button asChild className="w-full"><Link href={`/login?next=${encodeURIComponent(`/customer/workshops/${workshop.slug}`)}`}>ورود و رزرو نوبت</Link></Button>
      </div>
    );
  }
  if (done) {
    return (
      <div className="space-y-3 text-center" role="status">
        <CheckCircle2 className="mx-auto h-12 w-12 text-success" aria-hidden />
        <p className="font-bold">{done.status === "confirmed" ? "نوبت شما تأیید شد" : "درخواست نوبت ثبت شد"}</p>
        <p className="text-sm text-muted-foreground">شماره پیگیری: <span className="ltr font-semibold">{done.number}</span></p>
        <p className="text-sm">{jDateLong(done.starts_at)} — ساعت {jTime(done.starts_at)}</p>
        <Button asChild className="w-full"><Link href={`${appointmentsBase}/${done.id}`}>پیگیری نوبت</Link></Button>
      </div>
    );
  }
  const submit = async () => {
    if (!vehicle || !slot) return toast.error("خودرو و زمان نوبت را انتخاب کنید.");
    setBusy(true);
    try {
      const res = await post("/appointments/", { vehicle: Number(vehicle), branch: Number(branch), workshop_service: service ? Number(service) : null,
        starts_at: slot, customer_notes: notes, at_home: atHome, service_address: address });
      setDone(res);
      toast.success("نوبت ثبت شد.");
    } catch (e: any) {
      toast.error(e.message);
      slots.refetch();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <Label htmlFor="bk-vehicle">۱. خودرو</Label>
        {vehicleRows.length === 0 && !vehicles.isLoading ? (
          <Button variant="outline" className="w-full" onClick={() => router.push("/customer/vehicles/new")}>ابتدا خودروی خود را ثبت کنید</Button>
        ) : (
          <select id="bk-vehicle" className="flex h-10 w-full cursor-pointer rounded-lg border border-input bg-card px-3 text-sm" value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
            <option value="">انتخاب خودرو</option>
            {vehicleRows.map((v) => <option key={v.id} value={v.id}>{v.display_name} — {formatNumber(v.current_mileage)} کیلومتر</option>)}
          </select>
        )}
      </div>
      <div>
        <Label htmlFor="bk-service">۲. خدمت</Label>
        <select id="bk-service" className="flex h-10 w-full cursor-pointer rounded-lg border border-input bg-card px-3 text-sm" value={service} onChange={(e) => { setService(e.target.value); setSlot(""); }}>
          {workshop.services?.map((s: any) => <option key={s.id} value={s.id}>{s.display_title} — {formatToman(s.labor_price)}</option>)}
        </select>
        {selectedService && <p className="mt-1 text-xs text-muted-foreground"><Clock className="inline h-3 w-3" /> مدت تقریبی {formatNumber(selectedService.duration_minutes)} دقیقه</p>}
      </div>
      {workshop.branches?.length > 1 && (
        <div>
          <Label htmlFor="bk-branch">شعبه</Label>
          <select id="bk-branch" className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm" value={branch} onChange={(e) => { setBranch(e.target.value); setSlot(""); }}>
            {workshop.branches.map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
      )}
      <div>
        <p className="mb-1.5 text-sm font-medium">۳. روز</p>
        <div className="flex gap-1.5 overflow-x-auto pb-1 scrollbar-thin">
          {nextDays(14).map((d) => {
            const iso = isoDate(d);
            return (
              <button key={iso} type="button" onClick={() => { setDay(iso); setSlot(""); }} aria-pressed={day === iso}
                className={cn("min-w-[64px] cursor-pointer rounded-lg border px-2 py-2 text-center text-xs transition-colors", day === iso ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted")}>
                <span className="block">{d.toLocaleDateString("fa-IR", { weekday: "short", timeZone: "Asia/Tehran" })}</span>
                <span className="block font-bold">{d.toLocaleDateString("fa-IR-u-ca-persian", { day: "numeric", month: "short", timeZone: "Asia/Tehran" })}</span>
              </button>
            );
          })}
        </div>
      </div>
      <div>
        <p className="mb-1.5 text-sm font-medium">۴. ساعت</p>
        {slots.isLoading ? <p className="text-xs text-muted-foreground">در حال دریافت زمان‌های آزاد...</p> : (
          slots.data?.slots?.length ? (
            <div className="grid grid-cols-4 gap-1.5">
              {slots.data.slots.map((s: any) => (
                <button key={s.starts_at} type="button" disabled={!s.available} onClick={() => setSlot(s.starts_at)} aria-pressed={slot === s.starts_at}
                  className={cn("cursor-pointer rounded-lg border py-2 text-xs tabular-nums transition-colors disabled:cursor-not-allowed disabled:bg-muted disabled:text-muted-foreground/50 disabled:line-through",
                    slot === s.starts_at ? "border-primary bg-primary text-primary-foreground" : "hover:border-primary")}>
                  {jTime(s.starts_at)}
                </button>
              ))}
            </div>
          ) : <p className="rounded-lg bg-muted p-3 text-center text-xs text-muted-foreground">تعمیرگاه در این روز تعطیل است.</p>
        )}
      </div>
      {workshop.home_service && selectedService?.at_home_available && (
        <div className="space-y-2 rounded-lg border p-3">
          <label className="flex cursor-pointer items-center gap-2 text-sm"><input type="checkbox" checked={atHome} onChange={(e) => setAtHome(e.target.checked)} /> انجام خدمت در محل من</label>
          {atHome && <Input placeholder="آدرس محل انجام خدمت" value={address} onChange={(e) => setAddress(e.target.value)} />}
        </div>
      )}
      <div>
        <Label htmlFor="bk-notes">۵. توضیحات (اختیاری)</Label>
        <Textarea id="bk-notes" placeholder="مثلاً: صدای غیرعادی هنگام ترمز" value={notes} onChange={(e) => setNotes(e.target.value)} />
      </div>
      <Button className="w-full" size="lg" loading={busy} onClick={submit} disabled={!vehicle || !slot}>
        <CalendarCheck /> ثبت نوبت
      </Button>
      <p className="text-center text-xs text-muted-foreground">{workshop.auto_confirm_bookings ? "این تعمیرگاه نوبت‌ها را فوری تأیید می‌کند." : "نوبت پس از تأیید تعمیرگاه قطعی می‌شود."}</p>
    </div>
  );
}

export function WorkshopDetail({ slug, appointmentsBase, initial, initialReviews }: { slug: string; appointmentsBase?: string; initial?: any; initialReviews?: any }) {
  const q = useApi<any>(`/workshops/${encodeURIComponent(slug)}/`, undefined, { initialData: initial ?? undefined });
  const reviews = useApi<any>(`/workshops/${encodeURIComponent(slug)}/reviews/`, undefined, { initialData: initialReviews ?? undefined });
  const { user } = useAuth();
  const router = useRouter();
  const w = q.data;
  const hours = useMemo(() => {
    const b = w?.branches?.[0];
    const map: Record<number, any> = {};
    b?.working_hours?.forEach((h: any) => (map[h.weekday] = h));
    return map;
  }, [w]);
  if (q.isLoading) return <LoadingBlock rows={8} />;
  if (q.error || !w) return <ErrorState message={(q.error as Error)?.message} onRetry={() => q.refetch()} />;

  const contact = async () => {
    if (!user) return router.push("/login");
    try {
      const conv = await post("/messages/start/", { target: "workshop", id: w.id, message: `سلام، درباره خدمات ${w.name} سؤال دارم.` });
      router.push(`/customer/messages?c=${conv.id}`);
    } catch (e: any) {
      toast.error(e.message);
    }
  };
  const favorite = async () => {
    if (!user) return router.push("/login");
    await post("/customers/favorites/", { kind: "workshop", id: w.id }).then(() => toast.success("به علاقه‌مندی‌ها اضافه شد.")).catch((e) => toast.error(e.message));
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <div className="min-w-0 space-y-6">
        <Card className="overflow-hidden">
          <div className="h-36 bg-gradient-to-l from-primary to-ink sm:h-44" style={w.cover ? { backgroundImage: `url(${w.cover})`, backgroundSize: "cover" } : undefined} />
          <div className="relative px-5 pb-5">
            <div className="relative -mt-10 mb-3 grid h-20 w-20 place-items-center overflow-hidden rounded-2xl border-4 border-card bg-primary-soft text-2xl font-black text-primary shadow">
              {w.logo ? <img src={w.logo} alt={w.name} className="absolute inset-0 h-full w-full object-cover" /> : w.name[0]}
            </div>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <h1 className="flex flex-wrap items-center gap-2 text-xl font-bold">{w.name}<Badge tone="success"><ShieldCheck className="h-3 w-3" /> تأییدشده</Badge></h1>
                <p className="mt-1 text-sm text-muted-foreground">{w.type_display} · {w.city}{w.established_year ? ` · فعال از ${formatNumber(w.established_year)}` : ""}</p>
                <div className="mt-2 flex flex-wrap gap-2"><Rating value={w.rating_avg} count={w.rating_count} size="md" />{w.home_service && <Badge tone="success"><Home className="h-3 w-3" />خدمات در محل</Badge>}</div>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" onClick={favorite}><Heart /> ذخیره</Button>
                <Button variant="outline" size="sm" onClick={contact}><MessageSquare /> پیام</Button>
              </div>
            </div>
          </div>
        </Card>
        <Tabs defaultValue="services">
          <TabsList>
            <TabsTrigger value="services">خدمات و قیمت</TabsTrigger>
            <TabsTrigger value="about">درباره و ساعات کاری</TabsTrigger>
            <TabsTrigger value="reviews">نظرات ({formatNumber(w.rating_count)})</TabsTrigger>
          </TabsList>
          <TabsContent value="services">
            <Card className="divide-y">
              {w.services.length === 0 && <EmptyState title="خدمتی ثبت نشده است" />}
              {w.services.map((s: any) => (
                <div key={s.id} className="flex items-center justify-between gap-4 p-4">
                  <div>
                    <p className="font-semibold">{s.display_title}</p>
                    <p className="text-xs text-muted-foreground">{s.category_name} · حدود {formatNumber(s.duration_minutes)} دقیقه {s.at_home_available && "· قابل انجام در محل"}</p>
                    {s.price_rules?.filter((r: any) => r.is_offer).map((r: any) => <Badge key={r.id} tone="accent" className="mt-1">{r.label || "پیشنهاد ویژه"}: {formatToman(r.price)}</Badge>)}
                  </div>
                  <p className="shrink-0 text-left font-bold tabular-nums">{formatToman(s.labor_price)}{s.price_max > 0 && <span className="block text-xs font-normal text-muted-foreground">تا {formatToman(s.price_max)}</span>}</p>
                </div>
              ))}
            </Card>
          </TabsContent>
          <TabsContent value="about">
            <div className="grid gap-4 md:grid-cols-2">
              <Card><CardHeader><CardTitle>درباره</CardTitle></CardHeader><CardContent className="space-y-3 text-sm leading-7">
                <p>{w.description || "توضیحی ثبت نشده است."}</p>
                {w.phone && <p className="flex items-center gap-2"><Phone className="h-4 w-4 text-muted-foreground" /><a className="ltr" href={`tel:${w.phone}`}>{w.phone}</a></p>}
                {w.address && <p className="flex items-start gap-2"><MapPin className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" />{w.address}</p>}
                {!!w.supported_brands?.length && <div className="flex flex-wrap gap-1.5">{w.supported_brands.map((b: string) => <Badge key={b}>{b}</Badge>)}</div>}
                <DirectionsLinks directions={w.directions} />
              </CardContent></Card>
              <Card><CardHeader><CardTitle>ساعات کاری</CardTitle></CardHeader><CardContent>
                <ul className="space-y-1.5 text-sm">
                  {WEEKDAY_ORDER.map((d) => (
                    <li key={d} className="flex justify-between"><span>{WEEKDAYS[d]}</span>
                      <span className="tabular-nums text-muted-foreground">{!hours[d] || hours[d].is_closed ? "تعطیل" : `${formatNumber(hours[d].opens_at?.slice(0, 5))} تا ${formatNumber(hours[d].closes_at?.slice(0, 5))}`}</span></li>
                  ))}
                </ul>
              </CardContent></Card>
            </div>
            <div className="mt-4"><MapView markers={[{ id: w.id, lat: w.lat, lng: w.lng, label: w.name }]} height={240} /></div>
          </TabsContent>
          <TabsContent value="reviews">
            <Card className="divide-y">
              {!reviews.data?.results?.length && <EmptyState title="هنوز نظری ثبت نشده" description="نظرات فقط پس از انجام خدمت قابل ثبت است." />}
              {reviews.data?.results?.map((r: any) => (
                <div key={r.id} className="space-y-1 p-4">
                  <div className="flex items-center justify-between"><p className="text-sm font-semibold">{r.author_name}</p><Rating value={r.rating} /></div>
                  <p className="text-sm leading-7">{r.comment}</p>
                  <p className="text-xs text-muted-foreground">{jDate(r.created_at)}</p>
                  {r.response && <p className="mt-2 rounded-lg bg-muted p-3 text-sm"><span className="font-semibold">پاسخ تعمیرگاه: </span>{r.response}</p>}
                </div>
              ))}
            </Card>
          </TabsContent>
        </Tabs>
      </div>
      <Card className="h-fit lg:sticky lg:top-24">
        <CardHeader><CardTitle>رزرو آنلاین نوبت</CardTitle></CardHeader>
        <CardContent><BookingWidget workshop={w} appointmentsBase={appointmentsBase} /></CardContent>
      </Card>
    </div>
  );
}
