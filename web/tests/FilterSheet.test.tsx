import { render, screen, waitFor } from "@solidjs/testing-library";
import { createSignal, Show } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent } from "./helpers/settledFireEvent";
import { fakeMediaQueryList } from "./helpers/matchMedia";
import { FilterSheet, useFilterSheet } from "~/components/shell/FilterSheet";
import {
  MobileShellProvider,
  useMobileShell,
  type MobileShellContextValue,
} from "~/components/shell/MobileShellContext";

// #894: Concordance moved onto the shared sheet, which gained a footer, a body
// class, a local fallback outside the shell, and closes on its page's unmount.

let restore: () => void;
beforeEach(() => {
  const real = window.matchMedia.bind(window);
  window.matchMedia = vi.fn((q: string) => fakeMediaQueryList(q, q.includes("max-width")));
  restore = () => {
    window.matchMedia = real;
  };
});
afterEach(() => restore());

function Page() {
  const sheet = useFilterSheet();
  return (
    <>
      <button type="button" onClick={() => sheet.setOpen(true)}>
        open
      </button>
      <FilterSheet state={sheet} bodyClass="body" footer={<p>footer</p>}>
        <p>controls</p>
      </FilterSheet>
    </>
  );
}

describe("FilterSheet on mobile", () => {
  it("works outside the shell, with its footer inside the body class", () => {
    render(() => <Page />);
    expect(screen.queryByText("controls")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "open" }));
    const footer = screen.getByText("footer");
    expect(footer.parentElement?.classList.contains("body")).toBe(true);
    expect(footer.parentElement?.textContent).toContain("controls");
  });

  it("closes the shell's sheet when its page unmounts", async () => {
    let shell: MobileShellContextValue | undefined;
    const Probe = () => {
      shell = useMobileShell();
      return null;
    };
    const [mounted, setMounted] = createSignal(true);
    render(() => (
      <MobileShellProvider>
        <Probe />
        <Show when={mounted()}>
          <Page />
        </Show>
      </MobileShellProvider>
    ));
    fireEvent.click(screen.getByRole("button", { name: "open" }));
    expect(shell?.filtersSheetOpen()).toBe(true);
    setMounted(false);
    await waitFor(() => expect(shell?.filtersSheetOpen()).toBe(false));
  });
});
