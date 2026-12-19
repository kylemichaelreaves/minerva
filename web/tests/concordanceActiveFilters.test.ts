// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  DETAIL_FILTERS,
  INDEX_FILTERS,
  chipsOf,
  resetPatchOf,
  type DetailFilterState,
} from "~/Concordance/activeFilters";
import type { IndexNavPatch } from "~/Concordance/components/IndexPage";

// #902: each page listed its filter set by hand three times — the chips, the
// reset patch and the badge count — and #387's invariant ("the set shown and
// the set cleared are the same set") held only while they were kept in step.
// One table per page now; these check the invariant against the table, so a
// new filter that forgets to clear itself fails here.

const INDEX_ALL: IndexNavPatch = {
  letter: "g",
  pos: "NOUN",
  freqMin: 5,
  freqMax: 900,
  q: "geist",
};

const DETAIL_ALL: DetailFilterState = {
  lang: "deu",
  caseFilter: "Acc",
  numberFilter: "Plur",
  surface: "Geistes",
};

describe("the index page's filters", () => {
  it("shows a chip per set filter, freq as one chip over two fields", () => {
    const chips = chipsOf(INDEX_FILTERS, INDEX_ALL, vi.fn());
    expect(chips.map((c) => c.k)).toEqual(["letter", "POS", "freq", "q"]);
    expect(chips.find((c) => c.k === "freq")?.v).toBe("5–900");
    expect(chips.find((c) => c.k === "q")?.v).toBe('"geist"');
  });

  it("keeps 'all' as its short POS label", () => {
    const [chip] = chipsOf(INDEX_FILTERS, { pos: "all" }, vi.fn());
    expect(chip?.v).toBe("all");
  });

  it("resets exactly what it shows, and never scope (#387)", () => {
    const patch = resetPatchOf(INDEX_FILTERS);
    const after = { ...INDEX_ALL, ...patch };
    expect(chipsOf(INDEX_FILTERS, after, vi.fn())).toEqual([]);
    expect(Object.keys(patch).sort()).toEqual(["freqMax", "freqMin", "letter", "pos", "q"]);
    expect("scope" in patch).toBe(false);
  });

  it("removes one chip with that chip's own patch", () => {
    const navigate = vi.fn();
    chipsOf(INDEX_FILTERS, INDEX_ALL, navigate)
      .find((c) => c.k === "freq")
      ?.onRemove();
    expect(navigate).toHaveBeenCalledWith({ freqMin: undefined, freqMax: undefined });
  });
});

describe("the lemma page's filters", () => {
  it("labels case and number in the lemma's language, and italicises the surface", () => {
    const chips = chipsOf(DETAIL_FILTERS, DETAIL_ALL, vi.fn());
    expect(chips.map((c) => c.k)).toEqual(["case", "num", "surface"]);
    expect(chips.find((c) => c.k === "case")?.v).not.toBe("");
    expect(chips.find((c) => c.k === "surface")).toMatchObject({ v: "Geistes", italic: true });
    expect(chips.find((c) => c.k === "case")?.italic).toBeFalsy();
  });

  it("resets exactly what it shows, and never scope (#387)", () => {
    const patch = resetPatchOf(DETAIL_FILTERS);
    expect(chipsOf(DETAIL_FILTERS, { ...DETAIL_ALL, ...patch }, vi.fn())).toEqual([]);
    expect(Object.keys(patch).sort()).toEqual(["caseFilter", "numberFilter", "surface"]);
  });
});

describe("an empty value", () => {
  it("is no filter, on either page", () => {
    expect(chipsOf(DETAIL_FILTERS, { lang: "deu", surface: "" }, vi.fn())).toEqual([]);
    expect(chipsOf(INDEX_FILTERS, { q: "", pos: "", letter: "" }, vi.fn())).toEqual([]);
  });
});
