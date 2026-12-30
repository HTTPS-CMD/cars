import type { Metadata } from "next";

import { PanelShell } from "@/components/layouts/panel-shell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <PanelShell panel="customer">{children}</PanelShell>;
}

export const metadata: Metadata = { robots: { index: false, follow: false } };
