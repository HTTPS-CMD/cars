"use client";

import { use } from "react";

import { WorkshopDetail } from "@/features/workshops/workshop-detail";

export default function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  return <WorkshopDetail slug={decodeURIComponent(slug)} />;
}
