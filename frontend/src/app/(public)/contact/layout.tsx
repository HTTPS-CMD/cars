import type { Metadata } from "next";

export const metadata: Metadata = { title: "تماس با ما", description: "راه‌های ارتباط با پشتیبانی و تیم CARS." };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
