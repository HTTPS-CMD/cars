import { describe, expect, it } from "vitest";

import { isoToJalali, jalaliMonthLength, jalaliToIso, jalaliWeekday, toGregorian, toJalali } from "./jalali";

describe("jalali conversion", () => {
  it("converts known dates", () => {
    expect(toJalali(2025, 3, 21)).toEqual({ jy: 1404, jm: 1, jd: 1 });
    expect(toJalali(2026, 11, 24)).toEqual({ jy: 1405, jm: 9, jd: 3 });
    expect(toJalali(2024, 3, 20)).toEqual({ jy: 1403, jm: 1, jd: 1 });
    expect(toGregorian(1405, 9, 3)).toEqual({ gy: 2026, gm: 11, gd: 24 });
  });
  it("round-trips every day across several years", () => {
    for (let t = Date.UTC(2020, 0, 1); t < Date.UTC(2032, 0, 1); t += 86400000) {
      const d = new Date(t);
      const iso = d.toISOString().slice(0, 10);
      const j = isoToJalali(iso)!;
      expect(jalaliToIso(j.jy, j.jm, j.jd)).toBe(iso);
    }
  });
  it("knows month lengths and leap years", () => {
    expect(jalaliMonthLength(1405, 1)).toBe(31);
    expect(jalaliMonthLength(1405, 7)).toBe(30);
    expect(jalaliMonthLength(1403, 12)).toBe(30); // leap
    expect(jalaliMonthLength(1404, 12)).toBe(29);
  });
  it("computes Saturday-first weekdays", () => {
    expect(jalaliWeekday(1404, 1, 1)).toBe(6); // 21 Mar 2025 is a Friday (last day of a Saturday-first week)
  });
});
