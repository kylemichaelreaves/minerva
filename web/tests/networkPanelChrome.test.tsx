import { render, screen } from "@solidjs/testing-library";
import { describe, expect, it, vi } from "vitest";
import { flipTooltip } from "~/Network/tooltipPlacement";
import { LeaderboardPanel } from "~/Network/components/LeaderboardPanel";
import { VerificationPanel } from "~/Network/components/VerificationPanel";

// #895: the Network panels repeated their scaffolding and had drifted.

describe("flipTooltip", () => {
  const box = { w: 600, h: 300, tipW: 240, tipH: 110, gap: 10 };

  it("sits right of its anchor when it fits", () => {
    expect(flipTooltip({ ...box, x0: 100, x1: 120, y: 50 })).toEqual({ left: 130, top: 50 });
  });

  it("flips left of the anchor near the right edge, never past 0", () => {
    expect(flipTooltip({ ...box, x0: 500, x1: 520, y: 50 }).left).toBe(250);
    expect(flipTooltip({ ...box, w: 300, x0: 100, x1: 120, y: 50 }).left).toBe(0);
  });

  it("clamps vertically, which the arc tooltip never did", () => {
    expect(flipTooltip({ ...box, x0: 0, x1: 0, y: 280 }).top).toBe(190);
    expect(flipTooltip({ ...box, x0: 0, x1: 0, y: -20 }).top).toBe(0);
  });
});

describe("LeaderboardPanel", () => {
  const row = (n: number) => ({ author: "Kant", work: `W${String(n)}`, n });

  it("fills the leader's bar, even when the leader has one citation", () => {
    const { container } = render(() => <LeaderboardPanel rows={[row(1)]} onOpen={vi.fn()} />);
    const fill = container.querySelectorAll(".spark rect")[1];
    expect(fill?.getAttribute("width")).toBe("80");
  });

  it("is a labelled panel whose rows are real buttons", () => {
    const { container } = render(() => <LeaderboardPanel rows={[row(3)]} onOpen={vi.fn()} />);
    expect(container.querySelector('section.net-panel[data-panel="leaderboard"]')).not.toBeNull();
    expect(screen.getByRole("button").getAttribute("type")).toBe("button");
  });
});

describe("VerificationPanel", () => {
  it("is a labelled panel like the others", () => {
    const { container } = render(() => <VerificationPanel rows={[]} />);
    expect(container.querySelector('section.net-panel[data-panel="verification"]')).not.toBeNull();
    expect(screen.getByText("Verification coverage")).toBeTruthy();
  });

  it("draws each method's share of a row, reading every part the backend fills", () => {
    const parts = { manual: 1, rule_strong: 1, "rule+embed": 1, "rule+embed+llm": 1, rule_weak: 0 };
    const { container } = render(() => (
      <VerificationPanel rows={[{ author: "Kant", total: 4, parts, other: 0 }]} />
    ));
    const segs = [...container.querySelectorAll<HTMLElement>(".net-verif-bar span")];
    expect(segs.map((s) => s.style.width)).toEqual([
      "25.00%",
      "25.00%",
      "25.00%",
      "25.00%",
      "0.00%",
    ]);
    expect(segs[4]?.getAttribute("title")).toBe("rule_weak: 0");
  });
});
