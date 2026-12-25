// Polytonic Greek helpers for the Reader's hover-to-transliterate
// affordance. The server already converts Perseus beta-code to
// polytonic Unicode (see `src/minerva/transliterate.py`); this module
// goes the other direction — Greek → Latin romanization — for tooltip
// text shown next to a hovered word.
//
// Scheme: pragmatic ASCII classical.
//   - η → e, ω → o (no macrons; we want tooltips uncluttered)
//   - Rough breathing on a vowel → leading "h"
//   - Initial ρ with rough breathing → "rh"
//   - γ before γ/κ/ξ/χ → "n" (e.g. ἄγγελος → angelos)
//   - υ → y standalone, "u" as the second member of a diphthong
//     (αυ/ευ/ηυ/ου/ωυ)
//   - θ/φ/χ/ψ/ξ → th/ph/ch/ps/x
//   - Other accents and iota subscript dropped
//
// If a scheme with macrons or strict ALA-LC is wanted later, swap the
// table below; the callers stay the same.

import { stripMarks } from "~/utils/fold";

const GREEK_BASE: Record<string, string> = {
  α: "a",
  β: "b",
  γ: "g",
  δ: "d",
  ε: "e",
  ζ: "z",
  η: "e",
  θ: "th",
  ι: "i",
  κ: "k",
  λ: "l",
  μ: "m",
  ν: "n",
  ξ: "x",
  ο: "o",
  π: "p",
  ρ: "r",
  σ: "s",
  ς: "s",
  τ: "t",
  // υ is contextual — see the diphthong rule in `contextualLetter`. The table
  // value here is the standalone (non-diphthong) form.
  υ: "y",
  φ: "ph",
  χ: "ch",
  ψ: "ps",
  ω: "o",
};

// All regex literals here use \u escapes rather than literal
// combining marks — eslint's `no-misleading-character-class` rule
// flags unattached marks in character classes (they look like they
// belong to the preceding bracket), and editors render the orphans
// confusingly.
//
// Stripping the marks lives in `utils/fold.ts` as of #363, shared with the
// concordance's type-to-filter matching rather than duplicated here. It
// removes all of `\p{M}`, which covers the ranges this module cares about:
//   U+0300–U+036F  general combining diacritics (accents/breathings)
//   U+0345         combining ypogegrammeni (iota subscript)
//   U+0314         combining rough breathing (subset of the above)
const ROUGH_BREATHING = "\u0314";

// Combining rough breathing = U+0314. Its presence anywhere in the
// NFD form means the word starts with an aspirated vowel (or initial ρ).
function hasRoughBreathing(word: string): boolean {
  return word.normalize("NFD").includes(ROUGH_BREATHING);
}

/** The letters γ is nasal before. */
const NASALIZING = new Set(["γ", "κ", "ξ", "χ"]);
/** The vowels υ closes a diphthong after. */
const DIPHTHONG_OPENERS = new Set(["α", "ε", "η", "ο", "ω"]);

/** The romanization of a letter whose neighbours or position decide it, or
 *  undefined when the letter table does. `stripped` has no marks left. */
function contextualLetter(stripped: string, i: number, rough: boolean): string | undefined {
  const ch = stripped.charAt(i).toLowerCase();
  // γ-nasal rule: γ before γ/κ/ξ/χ surfaces as 'n' (Liddell-Scott
  // convention, e.g. ἄγγελος → angelos, not aggelos).
  if (ch === "γ" && NASALIZING.has(stripped.charAt(i + 1).toLowerCase())) return "n";
  // Initial ρ with rough breathing → 'rh' (e.g. ῥήτωρ → rhetor).
  if (ch === "ρ" && i === 0 && rough) return "rh";
  // Diphthong υ: when υ follows a back vowel (αυ, ευ, ηυ, ου, ωυ)
  // it's the diphthong's second element and is rendered 'u' rather
  // than the standalone 'y'. Checking the previous stripped char
  // (already accent-free) is enough — diacritics never sit between
  // the two vowels of a diphthong in NFC, and we're past NFD strip.
  if (ch === "υ" && DIPHTHONG_OPENERS.has(stripped.charAt(i - 1).toLowerCase())) return "u";
  return undefined;
}

export function romanize(word: string): string {
  if (!word) return word;
  const rough = hasRoughBreathing(word);
  const stripped = stripMarks(word);
  let out = "";
  for (let i = 0; i < stripped.length; i++) {
    const raw = stripped[i];
    if (raw === undefined) continue;
    out += contextualLetter(stripped, i, rough) ?? GREEK_BASE[raw.toLowerCase()] ?? raw;
  }
  // Diphthongs (αυ, ευ) don't get an aspirated 'h' wedged in front;
  // we only prepend 'h' when the word actually starts on a vowel and
  // the breathing is rough. The check looks at the *romanized*
  // output's first letter since by then γ-nasal and rh have already
  // been resolved.
  if (rough && /^[aeiou]/i.test(out)) {
    out = "h" + out;
  }
  // Preserve initial capitalization from the source word so proper
  // nouns (Ἀριστοτέλης → Aristoteles) keep their cap.
  const first = stripped.at(0);
  if (first !== undefined && first !== first.toLowerCase()) {
    out = out.charAt(0).toUpperCase() + out.slice(1);
  }
  return out;
}

// Script=Greek only, with no `\p{M}` arm (#367). A combining mark carries
// Script=Inherited and belongs to whatever base letter precedes it, so
// accepting one here made decomposed Latin read as Greek. Splitting text into
// words, where a mark does have to count, is `utils/words.ts`.
const GREEK_RE = /\p{Script=Greek}/u;

/** True when `text` contains any Greek letter, in either normalization form. */
export function containsGreek(text: string): boolean {
  return GREEK_RE.test(text);
}
