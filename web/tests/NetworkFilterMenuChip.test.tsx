import { fireEvent, render, screen } from "@solidjs/testing-library";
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
    fireEvent.click(screen.getByRole("menuitemcheckbox", { name: /Classical/ }));
    flush();
    expect(onToggle).toHaveBeenCalledWith("class");
  });
});

describe("<FilterMenuChip /> accessibility (#897)", () => {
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
    expect(trigger).toHaveAttribute("aria-haspopup", "menu");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(trigger);
    flush();
    expect(trigger).toHaveAttribute("aria-expanded", "true");
  });

  it("exposes each option's selected state, not just a ✓ glyph", () => {
    mount(["scrip"]);
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.getByRole("menuitemcheckbox", { name: /Scripture/ })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(screen.getByRole("menuitemcheckbox", { name: /Classical/ })).toHaveAttribute(
      "aria-checked",
      "false",
    );
  });

  it("returns focus to the chip when Escape closes the menu", () => {
    mount([]);
    fireEvent.keyDown(window, { key: "Escape" });
    flush();
    expect(screen.queryByRole("menu")).toBeNull();
    expect(document.activeElement).toBe(screen.getByTitle("Corpus filter"));
  });

  it("closes without stealing focus when the click lands outside", () => {
    const elsewhere = document.createElement("button");
    document.body.append(elsewhere);
    try {
      mount([]);
      elsewhere.focus();
      fireEvent.pointerDown(elsewhere);
      flush();
      expect(screen.queryByRole("menu")).toBeNull();
      expect(document.activeElement).toBe(elsewhere);
    } finally {
      elsewhere.remove();
    }
  });
});
