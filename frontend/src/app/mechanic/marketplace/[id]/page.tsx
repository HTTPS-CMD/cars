"use client";

import { use } from "react";

import { ProductDetail } from "@/features/marketplace/marketplace";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <ProductDetail id={id} base="/mechanic/marketplace" compareHref="/mechanic/compare" />;
}
