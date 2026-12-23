// The one list of non-Latin scripts the app can romanize (#900).
//
// The romanizers themselves differ for good reason and stay in `greek.ts`,
// `hebrew.ts` and `arabic.ts`. This module only answers "which one?", by
// language code where the caller knows it (the Reader) and by script where it
// has nothing but the text (the Concordance, type-to-filter).

import { containsArabic, romanize as romanizeArabic } from "~/utils/arabic";
import { containsGreek, romanize as romanizeGreek } from "~/utils/greek";
import { containsHebrew, romanize as romanizeHebrew } from "~/utils/hebrew";

export interface Script {
  /** Corpus language code written in this script. */
  lang: string;
  detect: (text: string) => boolean;
  /** Romanizes a single WORD; for anything longer use `romanizeText`. */
  romanize: (word: string) => string;
}

export const SCRIPTS: readonly Script[] = [
  { lang: "grc", detect: containsGreek, romanize: romanizeGreek },
  { lang: "heb", detect: containsHebrew, romanize: romanizeHebrew },
  { lang: "ara", detect: containsArabic, romanize: romanizeArabic },
];

/** The script a language is written in, or `undefined` for one already in
 *  Latin letters. */
export function scriptForLang(lang: string): Script | undefined {
  return SCRIPTS.find((s) => s.lang === lang);
}

/** The first script `text` contains, or `undefined` for Latin-script text. */
export function scriptOf(text: string): Script | undefined {
  return SCRIPTS.find((s) => s.detect(text));
}

/** Romanize per whitespace token. `romanize()` is documented for a single
 *  word: its rough-breathing and initial-ρ rules are word-initial, so a
 *  whole-string call mis-transliterates every word after the first
 *  (`περὶ ῥητορικῆς` → `peri retorikes`, losing the `rh`). */
export function romanizeText(script: Script, text: string): string {
  return text
    .split(/(\s+)/)
    .map((tok) => script.romanize(tok))
    .join("");
}
