const faDigits = "۰۱۲۳۴۵۶۷۸۹";

export function toFaDigits(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "";
  return String(value).replace(/\d/g, (d) => faDigits[Number(d)]);
}

export function toEnDigits(value: string): string {
  return value.replace(/[۰-۹]/g, (d) => String(faDigits.indexOf(d))).replace(/[٠-٩]/g, (d) => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
}

const numberFmt = new Intl.NumberFormat("fa-IR");

export function formatNumber(n: number | string | null | undefined): string {
  if (n === null || n === undefined || n === "") return "—";
  const num = typeof n === "string" ? Number(n) : n;
  if (Number.isNaN(num)) return String(n);
  return numberFmt.format(num);
}

/** Money is stored as integer Toman on the backend. */
export function formatToman(n: number | null | undefined, withUnit = true): string {
  if (n === null || n === undefined) return "—";
  return withUnit ? `${formatNumber(n)} تومان` : formatNumber(n);
}

export function formatCompactToman(n: number | null | undefined): string {
  if (!n) return "۰";
  const abs = Math.abs(n);
  if (abs >= 1_000_000_000) return `${formatNumber(Math.round((n / 1_000_000_000) * 10) / 10)} میلیارد`;
  if (abs >= 1_000_000) return `${formatNumber(Math.round((n / 1_000_000) * 10) / 10)} میلیون`;
  if (abs >= 1_000) return `${formatNumber(Math.round(n / 1_000))} هزار`;
  return formatNumber(n);
}

const dateFmt = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: "Asia/Tehran" });
const dateLongFmt = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { year: "numeric", month: "long", day: "numeric", weekday: "long", timeZone: "Asia/Tehran" });
const timeFmt = new Intl.DateTimeFormat("fa-IR", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Tehran", hour12: false });
const monthFmt = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { month: "short", day: "numeric", timeZone: "Asia/Tehran" });
const monthYearFmt = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { month: "long", year: "numeric", timeZone: "Asia/Tehran" });

function toDate(v: string | Date | null | undefined): Date | null {
  if (!v) return null;
  if (v instanceof Date) return v;
  // date-only strings are interpreted as Tehran local dates
  const d = /^\d{4}-\d{2}-\d{2}$/.test(v) ? new Date(`${v}T12:00:00+03:30`) : new Date(v);
  return Number.isNaN(d.getTime()) ? null : d;
}

export const jDate = (v?: string | Date | null) => (toDate(v) ? dateFmt.format(toDate(v)!) : "—");
export const jDateLong = (v?: string | Date | null) => (toDate(v) ? dateLongFmt.format(toDate(v)!) : "—");
export const jTime = (v?: string | Date | null) => (toDate(v) ? timeFmt.format(toDate(v)!) : "—");
export const jDateTime = (v?: string | Date | null) => (toDate(v) ? `${dateFmt.format(toDate(v)!)} — ${timeFmt.format(toDate(v)!)}` : "—");
export const jShort = (v?: string | Date | null) => (toDate(v) ? monthFmt.format(toDate(v)!) : "—");
export const jMonthYear = (v?: string | Date | null) => (toDate(v) ? monthYearFmt.format(toDate(v)!) : "—");

export function relativeTime(v?: string | null): string {
  const d = toDate(v);
  if (!d) return "—";
  const diff = (Date.now() - d.getTime()) / 1000;
  const rtf = new Intl.RelativeTimeFormat("fa", { numeric: "auto" });
  const abs = Math.abs(diff);
  if (abs < 60) return "همین الان";
  if (abs < 3600) return rtf.format(-Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(-Math.round(diff / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(-Math.round(diff / 86400), "day");
  return jDate(d);
}

export function formatKm(n?: number | null) {
  return n === null || n === undefined ? "—" : `${formatNumber(n)} کیلومتر`;
}

/** YYYY-MM-DD in Tehran for API date params. */
export function isoDate(d: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Tehran" }).format(d);
}

export const WEEKDAYS: Record<number, string> = { 5: "شنبه", 6: "یکشنبه", 0: "دوشنبه", 1: "سه‌شنبه", 2: "چهارشنبه", 3: "پنجشنبه", 4: "جمعه" };
export const WEEKDAY_ORDER = [5, 6, 0, 1, 2, 3, 4];

/** Iranian mobile numbers are 11 digits (09xxxxxxxxx). Accepts Persian/Arabic digits, drops everything else and caps the length. */
export const PHONE_MAX_LENGTH = 11;
export function normalizePhoneInput(value: string): string {
  return toEnDigits(value).replace(/\D/g, "").slice(0, PHONE_MAX_LENGTH);
}
