"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Toaster } from "sonner";

import { ApiError, bootstrapSession } from "@/lib/api";
import { watchTheme } from "@/lib/theme";

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: (count, err) => !(err instanceof ApiError && [400, 401, 403, 404].includes(err.status)) && count < (err instanceof ApiError && err.status === 0 ? 1 : 2), // network down: one retry only
          },
        },
      }),
  );
  useEffect(() => { void bootstrapSession(); }, []); // restore the session from the httpOnly refresh cookie
  // Follow device theme changes / other tabs even on pages without a theme picker; toasts match the page theme.
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const read = () => setDark(document.documentElement.classList.contains("dark"));
    read();
    return watchTheme(read);
  }, []);
  return (
    <QueryClientProvider client={client}>
      {children}
      <Toaster dir="rtl" theme={dark ? "dark" : "light"} position="top-center" richColors closeButton toastOptions={{ style: { fontFamily: "var(--font-vazir)" } }} />
    </QueryClientProvider>
  );
}
