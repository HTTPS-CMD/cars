import { describe, expect, it } from "vitest";

import { formatNumber, formatToman, isoDate, normalizePhoneInput, toEnDigits, toFaDigits } from "./format";

describe("digit conversion", () => {
  it("converts to Persian digits", () => expect(toFaDigits("0912")).toBe("۰۹۱۲"));
  it("converts Persian and Arabic digits back to English", () => {
    expect(toEnDigits("۰۹۱۲")).toBe("0912");
    expect(toEnDigits("٠٩١٢")).toBe("0912");
  });
});

describe("number formatting", () => {
  it("handles empty values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatToman(undefined)).toBe("—");
  });
  it("formats money in Toman", () => {
    expect(formatToman(1500000)).toContain("تومان");
    expect(formatToman(1500000, false)).not.toContain("تومان");
  });
});

describe("isoDate", () => {
  it("returns YYYY-MM-DD", () => expect(isoDate(new Date(2026, 0, 5))).toBe("2026-01-05"));
});

describe("normalizePhoneInput", () => {
  it("keeps at most 11 digits, converts Persian digits and drops non-digits", () => {
    expect(normalizePhoneInput("09121234567")).toBe("09121234567");
    expect(normalizePhoneInput("۰۹۱۲۱۲۳۴۵۶۷۸۹۹")).toBe("09121234567");
    expect(normalizePhoneInput("0912 123-4567 ab")).toBe("09121234567");
    expect(normalizePhoneInput("+98 912")).toBe("98912");
  });
});
