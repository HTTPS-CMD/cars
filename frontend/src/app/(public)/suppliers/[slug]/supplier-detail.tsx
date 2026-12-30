"use client";

import { MessageSquare } from "lucide-react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { DirectionsLinks } from "@/components/maps/map-view";
import { Rating } from "@/components/shared/misc";
import { ErrorState, KeyValue, LoadingBlock } from "@/components/shared/page";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/misc";
import { ProductCard } from "@/features/marketplace/marketplace";
import { useApi } from "@/hooks/use-api";
import { post } from "@/lib/api";
import { formatToman } from "@/lib/format";
import { useAuth } from "@/stores/auth";

export function SupplierDetail({ slug, initial, initialProducts }: { slug: string; initial?: any; initialProducts?: any }) {
  const q = useApi<any>(`/suppliers/${slug}/`, undefined, { initialData: initial ?? undefined });
  const products = useApi<any>(q.data ? "/products/" : null, { supplier: q.data?.id }, { initialData: initialProducts ?? undefined });
  const user = useAuth((s) => s.user);
  const router = useRouter();
  if (q.isLoading) return <div className="container py-8"><LoadingBlock /></div>;
  if (q.error) return <div className="container py-8"><ErrorState message={(q.error as Error).message} /></div>;
  const s = q.data;
  const contact = async () => {
    if (!user) return router.push("/login");
    const conv = await post("/messages/start/", { target: "supplier", id: s.id, message: "سلام، درباره کالاها سؤال دارم." }).catch((e) => toast.error(e.message));
    if (conv) router.push(`/${user.roles.includes("mechanic") || user.roles.includes("workshop_owner") ? "mechanic" : "customer"}/messages?c=${conv.id}`);
  };
  return (
    <div className="container space-y-6 py-8">
      <Card className="p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row">
          <div><h1 className="text-2xl font-bold">{s.company_name}</h1><p className="mt-1 text-sm text-muted-foreground">{s.business_type_display} · {s.city}</p>
            <div className="mt-2 flex flex-wrap gap-2"><Rating value={s.rating_avg} count={s.rating_count} size="md" />{s.categories.map((c: string) => <Badge key={c}>{c}</Badge>)}</div></div>
          <Button variant="outline" onClick={contact}><MessageSquare /> ارسال پیام</Button>
        </div>
        <p className="mt-4 leading-8 text-muted-foreground">{s.description}</p>
      </Card>
      <div className="grid gap-6 md:grid-cols-3">
        <Card><CardHeader><CardTitle>شرایط فروش</CardTitle></CardHeader><CardContent className="space-y-3">
          <KeyValue cols={1} items={[["حداقل سفارش", s.min_order_amount ? formatToman(s.min_order_amount) : "ندارد"], ["روش‌های ارسال", s.delivery_methods.join("، ") || "—"], ["مناطق تحت پوشش", s.service_regions.join("، ") || "—"]]} />
          <p className="text-sm leading-7"><b>مرجوعی: </b>{s.return_policy || "—"}</p><p className="text-sm leading-7"><b>گارانتی: </b>{s.warranty_policy || "—"}</p>
          <DirectionsLinks directions={s.directions} />
        </CardContent></Card>
        <div className="md:col-span-2"><div className="grid grid-cols-2 gap-3 lg:grid-cols-3">{products.data?.results?.map((p: any) => <ProductCard key={p.id} p={p} base="/marketplace" />)}</div></div>
      </div>
    </div>
  );
}
