// @vitest-environment node
import { describe, expect, it } from "vitest";
import { toggleIn } from "~/utils/toggleIn";

// #894: `cur.includes(x) ? cur.filter(...) : [...cur, x]` was written out at
// four call sites.
describe("toggleIn", () => {
  it("appends a missing item and removes a present one, without mutating", () => {
    const cur = ["a", "b"];
    expect(toggleIn(cur, "c")).toEqual(["a", "b", "c"]);
    expect(toggleIn(cur, "a")).toEqual(["b"]);
    expect(cur).toEqual(["a", "b"]);
  });

  it("treats a missing list as empty", () => {
    expect(toggleIn(undefined, "a")).toEqual(["a"]);
  });
});
