import { revalidatePath, revalidateTag } from "next/cache";
import { NextRequest, NextResponse } from "next/server";

import { BACKEND_API, isSameOrigin } from "@/lib/server/session";

export const dynamic = "force-dynamic";

/**
 * Called by the admin panel right after the brand colour (or another public setting) changes - or by the "clear site cache" button (scope "all") - to drop cached copies so the
 * next page view renders with the new value immediately instead of after the revalidation window. Admins only.
 */
export async function POST(req: NextRequest) {
  if (!isSameOrigin(req)) return NextResponse.json({ error: "forbidden" }, { status: 403 });
  const auth = req.headers.get("authorization") || "";
  if (!auth.startsWith("Bearer ")) return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  try {
    const r = await fetch(`${BACKEND_API}/auth/me/`, { headers: { Authorization: auth, Accept: "application/json" }, cache: "no-store", signal: AbortSignal.timeout(4000) });
    const me = r.ok ? await r.json() : null;
    if (!me || !(me.roles ?? []).includes("admin")) return NextResponse.json({ error: "forbidden" }, { status: 403 });
  } catch {
    return NextResponse.json({ error: "unavailable" }, { status: 503 });
  }
  const body = await req.json().catch(() => ({}));
  revalidateTag("meta");
  if (body?.scope === "all") {
    // every cached page and every cached API response used by server-rendered pages
    revalidateTag("api");
    revalidatePath("/", "layout");
  }
  return NextResponse.json({ ok: true, scope: body?.scope === "all" ? "all" : "meta" });
}
