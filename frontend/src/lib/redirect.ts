import { PANELS } from "@/components/layouts/nav";
import { homeFor } from "@/stores/auth";
import type { User } from "@/types";

/**
 * Where to send a user after login. A `next` target is honoured only when it is a same-site path the user may actually open:
 * a customer who logs in after an admin session must land in their own panel, not on an "access denied" page.
 */
export function postLoginTarget(next: string | null, user: User): string {
  if (!next || !next.startsWith("/") || next.startsWith("//")) return homeFor(user);
  const panel = PANELS[next.split("/")[1]];
  if (panel && !panel.roles.some((r) => user.roles.includes(r))) return homeFor(user);
  return next;
}
