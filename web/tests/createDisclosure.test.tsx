import { render } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import { flush } from "solid-js";
import { describe, expect, it, vi } from "vitest";
import {
  createDisclosure,
  type Disclosure,
  type DisclosureOptions,
} from "~/hooks/createDisclosure";
import { SuspendedSubtreeProvider } from "~/hooks/suspendedSubtree";

// The hook's own contract (#897), apart from either popup that uses it:
// Escape closes and returns focus to the trigger, an outside click closes
// and leaves focus where the user put it, and a closed disclosure does not
// claim Escape. Direct calls on the API are followed by `flush()`: Solid 2
// batches writes, and `fireEvent` here flushes on its own.

function mount(
  extra: Partial<DisclosureOptions> = {},
  opts: { suspended?: boolean; withTrigger?: boolean } = {},
) {
  let api!: Disclosure;
  let trigger!: HTMLButtonElement;
  let inside!: HTMLButtonElement;
  function Probe() {
    let root: HTMLDivElement | undefined;
    api = createDisclosure({
      root: () => root,
      ...(opts.withTrigger === false ? {} : { trigger: () => trigger }),
      ...extra,
    });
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
  const { unmount } = render(() => (
    <SuspendedSubtreeProvider suspended={() => opts.suspended ?? false}>
      <Probe />
    </SuspendedSubtreeProvider>
  ));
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

// #981: the options PopoverCard needs to move onto the hook. Its open state
// belongs to its caller (the card is mounted only while open), it closes by
// calling back, its anchor's click is not "outside", and it has no trigger to
// return focus to.
describe("createDisclosure for a caller-owned popup (#981)", () => {
  it("reads the caller's open state and reports every close to onClose", () => {
    const onClose = vi.fn();
    const { api, outside, dispose } = mount({ open: () => true, onClose }, { withTrigger: false });
    expect(api.open()).toBe(true);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.pointerDown(outside);
    expect(onClose).toHaveBeenCalledTimes(2);
    // The caller decides; the disclosure keeps no state of its own.
    expect(api.open()).toBe(true);
    dispose();
  });

  it("does not count a click on an ignored element as outside", () => {
    const onClose = vi.fn();
    const { outside, dispose } = mount({
      open: () => true,
      onClose,
      ignore: (t) => t === outside,
    });
    fireEvent.pointerDown(outside);
    expect(onClose).not.toHaveBeenCalled();
    // Control: a click elsewhere outside still closes, so the listener is live.
    fireEvent.pointerDown(document.body);
    expect(onClose).toHaveBeenCalledTimes(1);
    dispose();
  });

  it("registers neither listener while its subtree is suspended (#352)", () => {
    const onClose = vi.fn();
    const { outside, dispose } = mount({ open: () => true, onClose }, { suspended: true });
    // Not claimed: a suspended popup must not swallow the Escape meant for the
    // route on screen.
    expect(fireEvent.keyDown(window, { key: "Escape" })).toBe(true);
    fireEvent.pointerDown(outside);
    expect(onClose).not.toHaveBeenCalled();
    dispose();
  });

  it("closes on Escape without a trigger to return focus to", () => {
    const onClose = vi.fn();
    const { inside, dispose } = mount({ open: () => true, onClose }, { withTrigger: false });
    inside.focus();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(document.activeElement).toBe(inside);
    dispose();
  });
});

// Select (#981) handles Escape in its own combobox keydown, so only the
// focused control answers it. It takes the hook's outside click and nothing
// else.
describe("createDisclosure with escape: false", () => {
  it("leaves Escape to the caller but still closes on an outside click", () => {
    const onClose = vi.fn();
    const { outside, dispose } = mount({ open: () => true, onClose, escape: false });
    expect(fireEvent.keyDown(window, { key: "Escape" })).toBe(true);
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.pointerDown(outside);
    expect(onClose).toHaveBeenCalledTimes(1);
    dispose();
  });
});
