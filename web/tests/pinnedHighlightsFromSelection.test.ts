import { afterEach, describe, expect, it } from "vitest";
import { pinnedHighlightsFromSelection } from "~/Reader/utils";
import { must } from "./helpers/must";

afterEach(() => {
  document.body.replaceChildren();
});

describe("pinnedHighlightsFromSelection", () => {
  it("pins whole words, one highlight per chunk the selection touches", () => {
    document.body.innerHTML =
      '<div id="stage">' +
      '<div class="line" data-chunk-id="r-1"><span class="gw" data-offset="0">τοῦ</span> ' +
      '<span class="gw" data-offset="4">πατρός</span></div>' +
      '<div class="line" data-chunk-id="r-2"><span class="gw" data-offset="0">τοῦ</span> ' +
      '<span class="gw" data-offset="4">υἱοῦ</span></div></div>';
    const words = [...document.querySelectorAll(".gw")];
    const range = document.createRange();
    // From inside "πατρός" to inside the second chunk's "τοῦ".
    range.setStart(must(must(words[1]).firstChild), 2);
    range.setEnd(must(must(words[2]).firstChild), 1);
    const selection = { rangeCount: 1, isCollapsed: false, getRangeAt: () => range };

    expect(
      pinnedHighlightsFromSelection(
        selection as unknown as Selection,
        must(document.getElementById("stage")),
      ),
    ).toEqual([
      { chunkId: "r-1", start: 4, end: 10, saved: false },
      { chunkId: "r-2", start: 0, end: 3, saved: false },
    ]);
  });

  it("pins nothing for an empty selection, or outside the stage", () => {
    const range = document.createRange();
    const sel = (rangeCount: number, isCollapsed: boolean) =>
      ({ rangeCount, isCollapsed, getRangeAt: () => range }) as unknown as Selection;
    const stage = document.createElement("div");

    expect(pinnedHighlightsFromSelection(sel(1, false), undefined)).toEqual([]);
    expect(pinnedHighlightsFromSelection(sel(0, false), stage)).toEqual([]);
    expect(pinnedHighlightsFromSelection(sel(1, true), stage)).toEqual([]);
  });

  it("pins whole chunks between the ends, and skips lines with no word or id", () => {
    document.body.innerHTML =
      '<p id="before">x</p><div id="stage">' +
      '<div class="line" data-chunk-id="r-1"><span class="gw" data-offset="0">τοῦ</span> ' +
      '<span class="gw" data-offset="4">πατρός</span></div>' +
      '<div class="line" data-chunk-id="r-2">—</div>' +
      '<div class="line" data-chunk-id=""><span class="gw" data-offset="0">τοῦ</span></div></div>' +
      '<p id="after">y</p>';
    const range = document.createRange();
    range.setStart(must(document.getElementById("before")), 0);
    range.setEnd(must(document.getElementById("after")), 1);
    const selection = { rangeCount: 1, isCollapsed: false, getRangeAt: () => range };

    expect(
      pinnedHighlightsFromSelection(
        selection as unknown as Selection,
        must(document.getElementById("stage")),
      ),
    ).toEqual([{ chunkId: "r-1", start: 0, end: 10, saved: false }]);
  });
});
