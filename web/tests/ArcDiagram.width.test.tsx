// #890: ArcDiagram ran its own ResizeObserver and read a zero-size box as
// 1200px (`host.clientWidth || 1200`), so a diagram hidden under a
// `display:none` ancestor re-broke its rows at a width that did not exist.
// It now measures through `useElementSize`, which keeps the last good size.
import { render } from "@solidjs/testing-library";
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SyntaxToken } from "~/api/syntaxApi";
import { ArcDiagram } from "~/Syntax/components/ArcDiagram";

const tok = (id: number): SyntaxToken => ({
  id,
  form: "wort",
  lemma: null,
  upos: null,
  xpos: null,
  feats: null,
  misc: null,
  head: id === 1 ? 0 : 1,
  deprel: id === 1 ? "root" : "dep",
  start: id,
  end: id + 1,
  corrected: false,
});

let ticks: (() => void)[] = [];
const box = { w: 300, h: 60 };

beforeEach(() => {
  ticks = [];
  box.w = 300;
  box.h = 60;
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(cb: () => void) {
        ticks.push(cb);
      }
      observe() {
        /* ticks are fired by the test */
      }
      unobserve() {
        /* nothing to undo */
      }
      disconnect() {
        /* nothing to undo */
      }
    },
  );
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(() => box.w);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockImplementation(() => box.h);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ArcDiagram's width", () => {
  it("keeps its rows when a resize tick reads a collapsed 0×0 box", () => {
    const tokens = Array.from({ length: 20 }, (_, i) => tok(i + 1));
    const { container } = render(() => (
      <ArcDiagram tokens={tokens} hovered={null} onHover={vi.fn()} />
    ));
    flush();
    const rows = () => container.querySelectorAll(".syn-rowblock").length;
    const at300 = rows();
    expect(at300).toBeGreaterThan(1);

    box.w = 0;
    box.h = 0;
    for (const tick of ticks) tick();
    flush();
    expect(rows()).toBe(at300);
  });
});
