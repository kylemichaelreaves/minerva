// The UD part-of-speech inventory the picker offers, and nothing else.
//
// Closed on purpose, for the same reason `relations.ts` is: a wrong tag
// validates, exports, and is wrong, and nothing downstream reports it. But the
// specific hazard here is sharper than a typo. The German parser carries a
// TIGER/STTS tag alongside the UD one, and the TIGER tags are shaped exactly
// like UD tags — `NN`, `NE`, `ADJA`, `PRELS`, `VVFIN`. A shape check would
// admit every one of them, so membership is the only check worth having, and
// it is duplicated on the server (`syntax/validate.py::UPOS_TAGS`).
//
// NOT reused from `~/Reader/wordInfoMorph`'s `POS_LABEL`. That map is for
// prose display and carries 14 of the 17 — it omits `PUNCT`, `SYM` and `X`.
// `PUNCT` is precisely the tag whose mis-assignment is visible in this view:
// row wrapping breaks after punctuation (`layout/rows.ts`) and the
// topological-field bands split around it (`layout/fields.ts`), so a
// picker that could not reach it would leave the one POS error that moves
// the diagram uncorrectable. See #253.
//
// Groups follow the UD taxonomy — open class, closed class, other — so the
// list reads in the order a linguist scans rather than alphabetically.

import { closedInventory, group as g } from "./inventory";

export const POS = closedInventory([
  g("Open class", [
    ["NOUN", "noun"],
    ["PROPN", "proper noun"],
    ["VERB", "verb"],
    ["ADJ", "adjective"],
    ["ADV", "adverb"],
    ["INTJ", "interjection"],
  ]),
  g("Closed class", [
    ["AUX", "auxiliary or copula"],
    ["PRON", "pronoun"],
    ["DET", "determiner"],
    ["ADP", "preposition or postposition"],
    ["NUM", "numeral"],
    ["PART", "particle"],
    ["CCONJ", "coordinating conjunction"],
    ["SCONJ", "subordinating conjunction"],
  ]),
  g("Other", [
    ["PUNCT", "punctuation"],
    ["SYM", "symbol"],
    ["X", "other or unanalysable"],
  ]),
]);
