import { serverGet } from "@/lib/seo";

import { ServicesView } from "./services-view";

export const revalidate = 600;

export default async function ServicesPage() {
  const [cats, services] = await Promise.all([serverGet<any[]>("/services/categories/"), serverGet<any[]>("/services/")]);
  return <ServicesView initialCats={cats} initialServices={services} />;
}
