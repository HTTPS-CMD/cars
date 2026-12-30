import type { Metadata } from "next";

export const metadata: Metadata = { title: "خدمات خودرو", description: "فهرست خدمات تعمیر و نگهداری خودرو؛ از تعویض روغن تا تعمیرات تخصصی گیربکس، با امکان یافتن نزدیک‌ترین تعمیرگاه متخصص." };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
