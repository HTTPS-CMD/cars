import { describe, expect, it } from "vitest";

import type { User } from "@/types";

import { postLoginTarget } from "./redirect";

const user = (roles: string[]) => ({ roles } as unknown as User);

describe("postLoginTarget", () => {
  it("sends a customer who logs in after an admin session to their own panel, not the admin page", () => {
    expect(postLoginTarget("/admin/settings", user(["customer"]))).toBe("/customer");
  });
  it("honours a next target the user may open", () => {
    expect(postLoginTarget("/customer/vehicles", user(["customer"]))).toBe("/customer/vehicles");
    expect(postLoginTarget("/admin/users", user(["admin"]))).toBe("/admin/users");
    expect(postLoginTarget("/marketplace", user(["customer"]))).toBe("/marketplace"); // public pages are always fine
  });
  it("falls back to the role's home without a target and rejects external or protocol-relative targets", () => {
    expect(postLoginTarget(null, user(["supplier"]))).toBe("/supplier");
    expect(postLoginTarget("//evil.example", user(["customer"]))).toBe("/customer");
    expect(postLoginTarget("https://evil.example", user(["customer"]))).toBe("/customer");
  });
});
