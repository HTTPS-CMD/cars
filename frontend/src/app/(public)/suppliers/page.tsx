import { serverGet } from "@/lib/seo";

import { SuppliersView } from "./suppliers-view";

export const revalidate = 300;

export default async function SuppliersPage() {
  const [list, cats] = await Promise.all([serverGet<any>("/suppliers/"), serverGet<any[]>("/products/categories/", { revalidate: 600 })]);
  return <SuppliersView initial={list} initialCats={cats} />;
}
