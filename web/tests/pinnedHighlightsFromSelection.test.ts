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
});
