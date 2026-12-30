"use client";

import dynamic from "next/dynamic";
import type { ComponentProps } from "react";

/*
 * recharts is ~100 kB of JavaScript. Charts sit below the fold on dashboards, so they are loaded on demand as a separate
 * chunk instead of weighing down every panel page's first load.
 */
const placeholder = (h: number) => function ChartSkeleton() { return <div className="animate-pulse rounded-lg bg-muted/60" style={{ height: h }} aria-hidden />; };

type Impl = typeof import("./charts-impl");

export const TrendChart = dynamic<ComponentProps<Impl["TrendChart"]>>(() => import("./charts-impl").then((m) => m.TrendChart), { ssr: false, loading: placeholder(240) });
export const BarList = dynamic<ComponentProps<Impl["BarList"]>>(() => import("./charts-impl").then((m) => m.BarList), { ssr: false, loading: placeholder(260) });
export const Donut = dynamic<ComponentProps<Impl["Donut"]>>(() => import("./charts-impl").then((m) => m.Donut), { ssr: false, loading: placeholder(220) });
