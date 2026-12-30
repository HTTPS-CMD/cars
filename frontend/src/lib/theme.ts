/** Light / dark / follow-the-device theme. The choice lives in localStorage("theme"); "system" (default) follows prefers-color-scheme. */
export type ThemeChoice = "system" | "light" | "dark";

const KEY = "theme";
const EVENT = "themechange";

/** Inline <head> script: applies the theme before first paint so there is no light flash. Keep it tiny and dependency-free. */
export const THEME_SCRIPT = `(function(){try{var t=localStorage.getItem("${KEY}");var d=t==="dark"||(t!=="light"&&matchMedia("(prefers-color-scheme: dark)").matches);var e=document.documentElement;e.classList.toggle("dark",d);e.style.colorScheme=d?"dark":"light"}catch(_){}})()`;

export function getTheme(): ThemeChoice {
  try {
    const t = localStorage.getItem(KEY);
    return t === "light" || t === "dark" ? t : "system";
  } catch {
    return "system";
  }
}

const systemDark = () => typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches;

export function applyTheme(choice: ThemeChoice = getTheme()) {
  const dark = choice === "dark" || (choice === "system" && systemDark());
  const el = document.documentElement;
  el.classList.toggle("dark", dark);
  el.style.colorScheme = dark ? "dark" : "light";
}

export function setTheme(choice: ThemeChoice) {
  try {
    if (choice === "system") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, choice);
  } catch { /* private mode: still apply for this page */ }
  applyTheme(choice);
  window.dispatchEvent(new Event(EVENT));
}

/** Keeps the page in sync with device theme changes and with other tabs. Returns an unsubscribe function. */
export function watchTheme(onChange?: () => void) {
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  const sync = () => { applyTheme(); onChange?.(); };
  const onStorage = (e: StorageEvent) => { if (e.key === KEY || e.key === null) sync(); };
  mq.addEventListener("change", sync);
  window.addEventListener("storage", onStorage);
  window.addEventListener(EVENT, sync);
  return () => {
    mq.removeEventListener("change", sync);
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(EVENT, sync);
  };
}
