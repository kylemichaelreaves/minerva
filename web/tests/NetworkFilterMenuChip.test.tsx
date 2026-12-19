import { render, screen } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import { flush } from "solid-js";
import { describe, expect, it, vi } from "vitest";
import { FilterMenuChip } from "~/Network/components/FilterMenuChip";

const options = [
  { key: "class", label: "Classical" },
  { key: "scrip", label: "Scripture" },
];

function mount(selected: string[]) {
  const onToggle = vi.fn();
  const onClear = vi.fn();
  render(() => (
    <FilterMenuChip
      label="Corpus"
      value={selected.length ? `${selected.length}` : "all"}
      active={selected.length > 0}
      options={options}
      selected={selected}
      onToggle={onToggle}
      onClear={onClear}
    />
  ));
  fireEvent.click(screen.getByTitle("Corpus filter"));
  flush();
  return { onToggle, onClear };
}

describe("<FilterMenuChip />", () => {
  it("Clear calls onClear when something is selected", () => {
    const { onClear, onToggle } = mount(["scrip"]);
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    flush();
    expect(onClear).toHaveBeenCalledTimes(1);
    expect(onToggle).not.toHaveBeenCalled();
  });

  it("hides Clear when nothing is selected, and toggles an option by key", () => {
    const { onToggle } = mount([]);
    expect(screen.queryByRole("button", { name: "Clear" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Classical/ }));
    flush();
    expect(onToggle).toHaveBeenCalledWith("class");
  });
});

// #982: the options were a `role="menu"` of `menuitemcheckbox`es (#897), which
// promises arrow-key, Home/End and focus-on-open behaviour the chip never had.
// They are now toggle buttons in a labelled group, which promise only Tab.
describe("<FilterMenuChip /> accessibility (#897, #982)", () => {
  it("announces whether the menu is open", () => {
    render(() => (
      <FilterMenuChip
        label="Corpus"
        value="all"
        active={false}
        options={options}
        selected={[]}
        onToggle={vi.fn()}
        onClear={vi.fn()}
      />
    ));
    const trigger = screen.getByTitle("Corpus filter");
    expect(trigger).not.toHaveAttribute("aria-haspopup");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(trigger);
    flush();
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const group = screen.getByRole("group", { name: "Corpus filter" });
    expect(trigger).toHaveAttribute("aria-controls", group.closest(".net-menu")?.id);
  });

  it("exposes each option's selected state, not just a ✓ glyph", () => {
    mount(["scrip"]);
    expect(screen.queryByRole("menu")).toBeNull();
    expect(screen.queryAllByRole("menuitemcheckbox")).toEqual([]);
    expect(screen.getByRole("button", { name: /Scripture/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: /Classical/ })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("returns focus to the chip when Escape closes the menu", () => {
    mount([]);
    expect(screen.getByRole("group", { name: "Corpus filter" })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    flush();
    expect(screen.queryByRole("group")).toBeNull();
    expect(document.activeElement).toBe(screen.getByTitle("Corpus filter"));
  });

  it("closes without stealing focus when the click lands outside", () => {
    const elsewhere = document.createElement("button");
    document.body.append(elsewhere);
    try {
      mount([]);
      expect(screen.getByRole("group", { name: "Corpus filter" })).toBeInTheDocument();
      elsewhere.focus();
      fireEvent.pointerDown(elsewhere);
      flush();
      expect(screen.queryByRole("group")).toBeNull();
      expect(document.activeElement).toBe(elsewhere);
    } finally {
      elsewhere.remove();
    }
  });
});
