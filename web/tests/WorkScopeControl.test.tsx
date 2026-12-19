import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import WorkScopeControl from "~/features/Composer/WorkScopeControl";
import type { Work } from "~/utils/types";

const ethica = { work_id: 1, author: "Spinoza", display_title: "Ethica" } as Work;

function mount(scope: { workId: number; title: string } | null, onSet = vi.fn()) {
  render(() => (
    <WorkScopeControl
      scope={() => scope}
      works={() => [ethica]}
      ensureWorks={() => Promise.resolve()}
      onSet={onSet}
    />
  ));
  return onSet;
}

describe("<WorkScopeControl /> pill", () => {
  it("offers 'All works' when unscoped", () => {
    mount(null);
    expect(screen.getByRole("button", { name: "Scope: All works" })).toBeInTheDocument();
  });

  it("names the work when scoped and can clear it", () => {
    const onSet = mount({ workId: 1, title: "Ethica" });
    expect(screen.getByRole("button", { name: "Scope: Ethica" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /clear scope/i }));
    expect(onSet).toHaveBeenCalledWith(null);
  });

  it("shows the work's full title on hover, for a pill that truncates it", () => {
    mount({ workId: 1, title: "Ethica ordine geometrico demonstrata" });
    expect(
      screen.getByRole("button", { name: "Scope: Ethica ordine geometrico demonstrata" }),
    ).toHaveAttribute("title", "Ethica ordine geometrico demonstrata");
  });

  // The pill opens a dialog, and its chevron is decoration (#871).
  it.each([
    ["unscoped", null, "Scope: All works"],
    ["scoped", { workId: 1, title: "Ethica" }, "Scope: Ethica"],
  ] as const)("announces the picker it opens and hides its chevron (%s)", (_l, scope, name) => {
    mount(scope);
    const pill = screen.getByRole("button", { name });
    expect(pill).toHaveAttribute("aria-haspopup", "dialog");
    const chevron = pill.querySelector(".chat-scope__chevron");
    if (chevron) expect(chevron).toHaveAttribute("aria-hidden", "true");
    else expect(scope).not.toBeNull(); // the scoped pill carries no chevron
  });

  it("opens the picker from the pill", () => {
    mount(null);
    fireEvent.click(screen.getByRole("button", { name: "Scope: All works" }));
    expect(screen.getByPlaceholderText(/filter works/i)).toBeInTheDocument();
  });
});

describe("<WorkScopeControl /> disclosure (#897)", () => {
  it("announces whether the picker is open", () => {
    mount(null);
    const pill = screen.getByRole("button", { name: "Scope: All works" });
    expect(pill).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(pill);
    expect(pill).toHaveAttribute("aria-expanded", "true");
  });

  it("returns focus to the pill when Escape closes the picker", () => {
    mount(null);
    const pill = screen.getByRole("button", { name: "Scope: All works" });
    fireEvent.click(pill);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByPlaceholderText(/filter works/i)).toBeNull();
    expect(document.activeElement).toBe(pill);
  });
});
