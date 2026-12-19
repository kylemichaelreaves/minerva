import { render } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import { flush } from "solid-js";
import { describe, expect, it } from "vitest";
import { createDisclosure, type Disclosure } from "~/hooks/createDisclosure";

// The hook's own contract (#897), apart from either popup that uses it:
// Escape closes and returns focus to the trigger, an outside click closes
// and leaves focus where the user put it, and a closed disclosure does not
// claim Escape. Direct calls on the API are followed by `flush()`: Solid 2
// batches writes, and `fireEvent` here flushes on its own.

function mount() {
  let api!: Disclosure;
  let trigger!: HTMLButtonElement;
  let inside!: HTMLButtonElement;
  function Probe() {
    let root: HTMLDivElement | undefined;
    api = createDisclosure({ root: () => root, trigger: () => trigger });
    return (
      <div ref={root}>
        <button ref={trigger} type="button">
          trigger
        </button>
        <button ref={inside} type="button">
          inside
        </button>
      </div>
    );
  }
  const outside = document.createElement("button");
  document.body.append(outside);
  const { unmount } = render(() => <Probe />);
  return {
    api,
    trigger,
    inside,
    outside,
    dispose: () => {
      unmount();
      outside.remove();
    },
  };
}

describe("createDisclosure", () => {
  it("toggles open and closed", () => {
    const { api, dispose } = mount();
    expect(api.open()).toBe(false);
    api.toggle();
    flush();
    expect(api.open()).toBe(true);
    api.toggle();
    flush();
    expect(api.open()).toBe(false);
    dispose();
  });

  it("closes on Escape and returns focus to the trigger", () => {
    const { api, trigger, inside, dispose } = mount();
    api.setOpen(true);
    flush();
    inside.focus();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(api.open()).toBe(false);
    expect(document.activeElement).toBe(trigger);
    dispose();
  });

  it("does not claim Escape while closed", () => {
    const { api, dispose } = mount();
    // `fireEvent` returns false when a listener called preventDefault.
    expect(fireEvent.keyDown(window, { key: "Escape" })).toBe(true);
    expect(api.open()).toBe(false);
    dispose();
  });

  it("closes on an outside click without moving focus", () => {
    const { api, outside, dispose } = mount();
    api.setOpen(true);
    flush();
    outside.focus();
    fireEvent.pointerDown(outside);
    expect(api.open()).toBe(false);
    expect(document.activeElement).toBe(outside);
    dispose();
  });

  it("stays open on a click inside", () => {
    const { api, inside, dispose } = mount();
    api.setOpen(true);
    flush();
    fireEvent.pointerDown(inside);
    expect(api.open()).toBe(true);
    dispose();
  });

  it("close(false) closes without moving focus", () => {
    const { api, inside, dispose } = mount();
    api.setOpen(true);
    flush();
    inside.focus();
    api.close(false);
    flush();
    expect(api.open()).toBe(false);
    expect(document.activeElement).toBe(inside);
    dispose();
  });
});
