// The UD relation inventory the picker offers, and nothing else.
//
// This list is closed on purpose. A mistyped relation is silent data
// corruption: it validates, it exports, and it is wrong — nothing downstream
// will ever tell you. So the picker filters this inventory and never accepts
// free text, and `validateDeprel` refuses anything absent from it.
//
// BOTH SUBTYPE FAMILIES ARE PRESENT, and that is the whole reason the list is
// hand-curated rather than derived from whatever the parser emitted. Stanza's
// German is GSD-trained while the corrected trees are HDT-style: the machine
// writes `obj` and `acl` exactly where a corrector reaches for `expl:pv` and
// `acl:relcl`. Offering one family would mean the correction the user wants
// is not in the list — which is the failure the picker exists to prevent.
//
// Groups follow the UD v2 taxonomy so the list reads in the order a linguist
// expects, not alphabetically.

import { closedInventory, group as g } from "./inventory";

export const RELATIONS = closedInventory([
  g("Core arguments", [
    ["nsubj", "nominal subject"],
    ["nsubj:pass", "subject of a passive"],
    ["obj", "direct object"],
    ["iobj", "indirect object"],
    ["csubj", "clausal subject"],
    ["ccomp", "clausal complement"],
    ["xcomp", "open clausal complement"],
  ]),
  g("Non-core dependents", [
    ["obl", "oblique nominal"],
    ["obl:arg", "oblique argument"],
    ["obl:tmod", "temporal modifier"],
    ["advmod", "adverbial modifier"],
    ["advcl", "adverbial clause"],
    ["aux", "auxiliary"],
    ["aux:pass", "passive auxiliary"],
    ["cop", "copula"],
    ["mark", "subordinating marker"],
    ["expl", "expletive"],
    ["expl:pv", "reflexive of a pronominal verb"],
    ["vocative", "vocative"],
    ["discourse", "discourse element"],
    ["dislocated", "dislocated element"],
  ]),
  g("Nominal dependents", [
    ["nmod", "nominal modifier"],
    ["nmod:poss", "possessive modifier"],
    ["amod", "adjectival modifier"],
    ["nummod", "numeric modifier"],
    ["appos", "appositional modifier"],
    ["det", "determiner"],
    ["det:poss", "possessive determiner"],
    ["clf", "classifier"],
    ["case", "case marker"],
    ["acl", "clausal modifier of a noun"],
    ["acl:relcl", "relative clause"],
  ]),
  g("Coordination & multiword", [
    ["conj", "conjunct"],
    ["cc", "coordinating conjunction"],
    ["fixed", "fixed multiword"],
    ["flat", "flat multiword"],
    ["flat:name", "flat — proper name"],
    ["compound", "compound"],
    ["compound:prt", "separable verb particle"],
    ["list", "list"],
    ["parataxis", "parataxis"],
  ]),
  g("Other", [
    ["root", "root of the sentence"],
    ["punct", "punctuation"],
    ["orphan", "orphan (ellipsis)"],
    ["goeswith", "goes with"],
    ["reparandum", "disfluency overridden"],
    ["dep", "unspecified"],
  ]),
]);
