import { render } from "@solidjs/testing-library";
import { describe, expect, it, vi } from "vitest";
import { ArcPanel } from "~/Network/components/ArcPanel";
import { Atlas } from "~/Network/components/Atlas";
import { HeatmapPanel } from "~/Network/components/HeatmapPanel";
import { LeaderboardPanel } from "~/Network/components/LeaderboardPanel";
import { MatrixPanel } from "~/Network/components/MatrixPanel";
import { Chrome } from "~/Reader/components/Chrome";

// A chart is announced by name; an icon or a bar that repeats the text beside
// it is hidden. An unnamed <svg> is neither.
const svgs = (container: HTMLElement) => [...container.querySelectorAll("svg")];

describe("chart svgs have a name", () => {
  it.each([
    ["Atlas", () => <Atlas onPickAuthor={vi.fn()} stats={null} isMobile={() => false} />],
    ["MatrixPanel", () => <MatrixPanel authors={[]} cells={[]} onOpenPair={vi.fn()} />],
    [
      "ArcPanel",
      () => (
        <ArcPanel
          authors={[]}
          matrixCells={[]}
          topPairsAll={[]}
          topPairsNonScrip={[]}
          topPairsPerAuthor={[]}
          onOpenPair={vi.fn()}
        />
      ),
    ],
    ["HeatmapPanel", () => <HeatmapPanel authors={[]} cells={[]} sections={[]} />],
  ])("%s", (_name, ui) => {
    const { container } = render(ui);
    const charts = svgs(container);
    expect(charts.length).toBeGreaterThan(0);
    for (const svg of charts) expect(svg.getAttribute("aria-label")).toBeTruthy();
  });
});

describe("decorative svgs are hidden", () => {
  it("the leaderboard bar, whose count is printed beside it", () => {
    const row = { author: "Plato", work: "Republic", n: 3 };
    const { container } = render(() => <LeaderboardPanel rows={[row]} onOpen={vi.fn()} />);
    expect(svgs(container).map((s) => s.getAttribute("aria-hidden"))).toEqual(["true"]);
  });

  it("the Reader's back arrow, whose button carries the name", () => {
    const { container } = render(() => (
      <Chrome meta={null} target="eng" onTarget={vi.fn()} onBack={vi.fn()} />
    ));
    const icon = container.querySelector('button[aria-label="Back"] svg');
    expect(icon?.getAttribute("aria-hidden")).toBe("true");
  });
});
