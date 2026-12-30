/** Brand colour helpers shared by the server layout and the admin settings page (pure functions, safe on the client). */
/** Converts "#RRGGBB" into the CSS variable overrides used by the design tokens (HSL triplets), or null if invalid. */
export function brandCss(hex: unknown): string | null {
  if (typeof hex !== "string" || !/^#[0-9a-fA-F]{6}$/.test(hex)) return null;
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
  const sat = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  let h = 0;
  if (d) h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  h = Math.round(((h * 60) + 360) % 360);
  const S = Math.round(sat * 100), L = Math.round(l * 100);
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  const fg = lum > 0.4 ? "222 47% 11%" : "0 0% 100%";   // keep text readable on the brand colour
  // Dark theme: lift the colour to >=62% lightness so it reads on dark surfaces; dark text on it unless it stays too dark.
  const DL = Math.max(L, 62);
  const dfg = lum2(h, S, DL) > 0.18 ? "222 47% 9%" : "0 0% 100%";
  return `:root{--primary:${h} ${S}% ${L}%;--ring:${h} ${S}% ${L}%;--primary-foreground:${fg};--primary-soft:${h} ${Math.min(S, 100)}% 96%}`
    + `:root.dark{--primary:${h} ${S}% ${DL}%;--ring:${h} ${S}% ${DL}%;--primary-foreground:${dfg};--primary-soft:${h} ${Math.min(S, 50)}% 18%}`;
}

/** Relative luminance of an HSL colour (h in degrees, s/l in percent). */
function lum2(h: number, s: number, l: number): number {
  const S = s / 100, L = l / 100, a = S * Math.min(L, 1 - L);
  const f = (n: number) => { const k = (n + h / 30) % 12; return L - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(f(0)) + 0.7152 * lin(f(8)) + 0.0722 * lin(f(4));
}
