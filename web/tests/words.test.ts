// @vitest-environment node
import { describe, it, expect } from "vitest";
import { must } from "./helpers/must";
import { tokenizeWords } from "~/utils/words";

describe("tokenizeWords", () => {
  it("splits words from spacing and punctuation, with offsets", () => {
    expect(tokenizeWords("πᾶσα τέχνη, καὶ")).toEqual([
      { word: true, s: "πᾶσα", offset: 0 },
      { word: false, s: " ", offset: 4 },
      { word: true, s: "τέχνη", offset: 5 },
      { word: false, s: ", ", offset: 10 },
      { word: true, s: "καὶ", offset: 12 },
    ]);
  });

  it("keeps a decomposed Greek word whole across its own accents", () => {
    const nfd = "ἄνθρωπος".normalize("NFD");
    expect(tokenizeWords(nfd)).toEqual([{ word: true, s: nfd, offset: 0 }]);
  });

  // #422. The Reader wraps every `word: true` run in the `.gw` hover
  // affordance, so what counts as a word here is what a reader can hover.
  // A combining mark standing between non-letters is its own run, and
  // typing that run as a word puts a hover target on a recitation sign.
  //
  // Measured over the whole live index when this was filed: 4,367 such
  // runs across 2,643 of 426,514 chunks, every sampled one a Quran waqf
  // mark. The four below are those samples' characters.
  it.each([
    ["ۛ", "ARABIC SMALL HIGH THREE DOTS"],
    ["ۖ", "ARABIC SMALL HIGH LIGATURE SAD WITH LAM WITH ALEF MAKSURA"],
    ["ۗ", "ARABIC SMALL HIGH LIGATURE QAF WITH LAM WITH ALEF MAKSURA"],
    ["ۚ", "ARABIC SMALL HIGH JEEM"],
  ])("does not type the standalone waqf mark %s (%s) as a word", (mark) => {
    const toks = tokenizeWords(`رَيْبَ ${mark} فِيهِ`);
    const markTok = toks.find((t) => t.s === mark);
    expect(markTok).toBeDefined();
    expect(must(markTok).word).toBe(false);
  });

  it("types the waqf mark's neighbours as words, from the filed example", () => {
    // The whole line from the issue. Only the pause mark should drop out;
    // the four vocalized words must survive, or the fix has traded a
    // spurious hover target for four missing ones.
    expect(
      tokenizeWords("بُ لَا رَيْبَ ۛ فِيهِ")
        .filter((t) => t.word)
        .map((t) => t.s),
    ).toEqual(["بُ", "لَا", "رَيْبَ", "فِيهِ"]);
  });

  it("keeps marks attached to their host letter rather than splitting them", () => {
    // `TOKEN_RE` must keep `\p{M}` so a mark continues its host's run.
    // This is the half of the pair that is load-bearing: dropping `\p{M}`
    // there would split `رَيْبَ` into a letter run and a mark run.
    const toks = tokenizeWords("رَيْبَ");
    expect(toks.filter((t) => t.word).map((t) => t.s)).toEqual(["رَيْبَ"]);
  });

  it("types an NFD-decomposed Latin word as one word", () => {
    // `é` as e + U+0301. The host letter makes the run a word; the fix
    // must not depend on the run being mark-free, only on it having a
    // letter somewhere.
    const nfd = "créer".normalize("NFD");
    // Guard the premise: assert this string really is decomposed, or the
    // test silently checks the precomposed path and its name lies.
    expect(nfd).not.toBe("créer".normalize("NFC"));
    expect(nfd.length).toBeGreaterThan("créer".normalize("NFC").length);
    expect(
      tokenizeWords(nfd)
        .filter((t) => t.word)
        .map((t) => t.s),
    ).toEqual([nfd]);
  });

  it("preserves offsets across a dropped-to-punctuation mark run", () => {
    // The Reader maps hover targets onto term-occurrence spans by these
    // offsets, so reclassifying a run must not shift them.
    const text = "رَيْبَ ۛ فِيهِ";
    for (const t of tokenizeWords(text)) {
      expect(text.slice(t.offset, t.offset + t.s.length)).toBe(t.s);
    }
  });
});
