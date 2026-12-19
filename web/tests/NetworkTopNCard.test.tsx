import { render, screen } from "@solidjs/testing-library";
import { createSignal, flush } from "solid-js";
import { describe, expect, it } from "vitest";
import { NetworkTopNCard } from "~/Network/components/NetworkTopNCard";

interface Row {
  name: string;
}

const a: Row = { name: "Plato" };
const b: Row = { name: "Kant" };
const c: Row = { name: "Hegel" };

function rowTexts(): string[] {
  return screen.getAllByTestId("row").map((el) => el.textContent);
}

describe("<NetworkTopNCard />", () => {
  it("renders title, meta, and only the first `limit` rows with their index", () => {
    render(() => (
      <NetworkTopNCard
        title="Top author pairs"
        meta="2 of 3"
        items={[a, b, c]}
        limit={2}
        dataPanel="toppairs"
        renderRow={(item, i) => <div data-testid="row">{`${i}:${item.name}`}</div>}
      />
    ));
    expect(screen.getByText("Top author pairs")).toBeTruthy();
    expect(screen.getByText("2 of 3")).toBeTruthy();
    expect(rowTexts()).toEqual(["0:Plato", "1:Kant"]);
    // No "Show all" control, even with rows past the limit: nothing exists
    // for it to open, and no caller ever wired it (#896).
    expect(screen.queryByRole("button")).toBeNull();
  });

  // Regression: the row body used to call `renderRow(item, i())` directly
  // inside <For>'s untracked mapper, so a row kept the index it was first
  // built with after the same object moved to a new position.
  it("re-renders a moved row with its NEW index", () => {
    const [items, setItems] = createSignal<Row[]>([a, b, c]);
    render(() => (
      <NetworkTopNCard
        title="t"
        meta="m"
        items={items()}
        limit={10}
        dataPanel="toppairs"
        renderRow={(item, i) => <div data-testid="row">{`${i}:${item.name}`}</div>}
      />
    ));
    expect(rowTexts()).toEqual(["0:Plato", "1:Kant", "2:Hegel"]);

    setItems([c, a, b]);
    flush();
    expect(rowTexts()).toEqual(["0:Hegel", "1:Plato", "2:Kant"]);
  });
});
