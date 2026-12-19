import { render, screen } from "@solidjs/testing-library";
import { describe, expect, it, vi } from "vitest";
import { fireEvent } from "./helpers/settledFireEvent";
import { must } from "./helpers/must";
import { RemovableChip } from "~/Concordance/components/RemovableChip";

// #893: the removable chip was written four times in TSX and three in CSS,
// and the copies had drifted: a 15px or 14px close button, two aria-label
// patterns, stopPropagation in two of three, and an `italic` flag that no
// CSS rule read while every rail value was italic anyway.

describe("RemovableChip", () => {
  it("names its close button after the filter and removes only itself", () => {
    const onRemove = vi.fn();
    const outer = vi.fn();
    render(() => (
      <div onClick={outer}>
        <RemovableChip k="POS" v="noun" onRemove={onRemove} />
      </div>
    ));
    fireEvent.click(screen.getByRole("button", { name: "Remove POS: noun" }));
    expect(onRemove).toHaveBeenCalledTimes(1);
    expect(outer).not.toHaveBeenCalled();
  });

  it("is italic only when asked", () => {
    const { container } = render(() => (
      <>
        <RemovableChip k="case" v="Acc" onRemove={vi.fn()} />
        <RemovableChip k="surface" v="Geistes" italic onRemove={vi.fn()} />
      </>
    ));
    const values = [...container.querySelectorAll(".conc-chip .v")];
    expect(values.map((v) => v.classList.contains("italic"))).toEqual([false, true]);
  });

  it("takes an explicit label, a title and the clipped variant for long names", () => {
    const { container } = render(() => (
      <RemovableChip
        v="Phänomenologie des Geistes"
        title="Phänomenologie des Geistes"
        clip
        ariaLabel="Remove Phänomenologie des Geistes from the scope"
        onRemove={vi.fn()}
      />
    ));
    const chip = container.querySelector(".conc-chip");
    expect(chip?.classList.contains("conc-chip--clip")).toBe(true);
    expect(chip?.querySelector(".k")).toBeNull();
    expect(chip?.querySelector(".v")?.getAttribute("title")).toBe("Phänomenologie des Geistes");
    expect(
      screen.getByRole("button", { name: "Remove Phänomenologie des Geistes from the scope" }),
    ).toBeTruthy();
  });
});

describe("SearchField (#893)", () => {
  it("reports each keystroke's value, and keeps the container's own class", async () => {
    const { SearchField } = await import("~/Concordance/components/SearchField");
    const onInput = vi.fn();
    const { container } = render(() => (
      <SearchField class="fr-search" placeholder="Find work…" value="" onInput={onInput} />
    ));
    const box = container.querySelector(".conc-search.fr-search");
    const input = box?.querySelector("input");
    expect(input?.getAttribute("placeholder")).toBe("Find work…");
    fireEvent.input(must(input), { target: { value: "Phän" } });
    expect(onInput).toHaveBeenCalledWith("Phän");
  });
});
