import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PANELS } from "@/components/layouts/nav";

import { StatusBadge } from "./status";

describe("StatusBadge", () => {
  it("renders the provided label", () => {
    render(<StatusBadge status="paid" label="پرداخت شده" />);
    expect(screen.getByText("پرداخت شده")).toBeInTheDocument();
  });
  it("renders nothing without a status", () => {
    const { container } = render(<StatusBadge status={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("panel navigation", () => {
  it("has unique hrefs inside each panel and every panel has roles", () => {
    for (const panel of Object.values(PANELS)) {
      const hrefs = panel.groups.flatMap((g) => g.items.map((i) => i.href));
      expect(new Set(hrefs).size).toBe(hrefs.length);
      expect(panel.roles.length).toBeGreaterThan(0);
      hrefs.forEach((h) => expect(h.startsWith(`/${panel.key}`)).toBe(true));
    }
  });
});
