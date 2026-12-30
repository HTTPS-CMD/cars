import type { Metadata } from "next";

export const metadata: Metadata = { title: "جستجو", description: "جستجو در تعمیرگاه‌ها، قطعات و تأمین‌کنندگان.", robots: { index: false, follow: true } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
