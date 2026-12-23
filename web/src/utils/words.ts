// Script-agnostic word tokenisation (#900; it lived in `greek.ts` while the
// Reader was Greek-only).
//
// `\p{L}` covers Latin, Greek, Cyrillic, Hebrew, Arabic, …
//
// The two constants below are deliberately NOT the same class, and the
// asymmetry is the whole point (#422, generalising #367's split of "is this
// Greek?" from "does this character continue the run?"):
//
//   - `TOKEN_RE` keeps `\p{M}` so a combining mark continues its host
//     letter's run instead of splitting it. Load-bearing: without it,
//     vocalized `رَيْبَ` fragments into letter and mark runs, and `ἄνθρωπος`
//     in NFD splits at its own breathing.
//   - `LETTER_RE` is mark-FREE, because its question is "is this run a
//     word?" and a run of nothing but marks is not one. A mark standing
//     between non-letters — a Quranic waqf (pause) mark, say — is its own
//     run, and `\p{M}` here typed it `word: true`, giving 4,367 recitation
//     signs across the corpus the Reader's per-word hover affordance.
const LETTER_RE = /\p{L}/u;
const TOKEN_RE = /[\p{L}\p{M}]+|[^\p{L}\p{M}]+/gu;

export interface TextRun {
  /** True iff this run is a word (any letter script). False for
   *  whitespace + punctuation runs. */
  word: boolean;
  s: string;
  /** Character offset where this run starts in the input string.
   *  Used by the Reader to map a word against term-occurrence spans
   *  whose offsets are anchored to the same chunk text. */
  offset: number;
}

/** Tokenise any-script source text into alternating word / non-word
 *  runs. The Reader renders its per-word `.gw` hover affordance from
 *  these, for every source language. */
export function tokenizeWords(text: string): TextRun[] {
  const out: TextRun[] = [];
  for (const m of text.matchAll(TOKEN_RE)) {
    out.push({ word: LETTER_RE.test(m[0]), s: m[0], offset: m.index });
  }
  return out;
}
