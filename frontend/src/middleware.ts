import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * UX guard only: panel routes need a session marker cookie, otherwise the visitor is sent to the login page before any
 * panel HTML is served. This is NOT an authorization boundary — every API call is authorised by the backend, and the
 * PanelShell additionally checks the user's roles.
 */
export function middleware(request: NextRequest) {
  if (!request.cookies.get("cars_session")) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", request.nextUrl.pathname + request.nextUrl.search);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = { matcher: ["/customer/:path*", "/mechanic/:path*", "/supplier/:path*", "/admin/:path*"] };
