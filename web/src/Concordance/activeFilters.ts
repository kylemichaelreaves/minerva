// The active-filter set of each Concordance page, as one table (#902).
//
// Each page used to list its filters by hand three times: the chips in the
// strip, the patch "reset all" sends, and the count on the mobile badge.
// #387's rule, that the set shown and the set cleared are the same set,
// held only while those three lists were kept in step. Now each page has
// one table, and the chips, the reset patch and the count all derive from
// it.
//
// Scope (author, work) is deliberately in neither table (#387). Narrowing
// scope is a directed navigation the reader performed, and a filter reset
// that dropped it would discard that with no undo. Scope keeps its own
// controls: the ScopePill breadcrumb on the index page, and the segmented
// Work/Author/Corpus bar on the lemma page.

import type { IndexNavPatch } from "~/Concordance/components/IndexPage";
import { POS_OPTIONS, caseLabelFor, numberLabelFor } from "~/Concordance/constants";

/** One removable chip: its key, its displayed value, and how to clear it. */
export interface FilterChip {
  k: string;
  v: string;
  /** The value is a word form, set in italics (the lemma page's surface). */
  italic?: boolean;
  onRemove: () => void;
}

/** One filter on a page. `value` reads the chip text off the page's state,
 *  or `undefined` when the filter is not set; `clear` is the patch that
 *  unsets it, which is also its share of "reset all". */
export interface FilterDescriptor<S, P> {
  k: string;
  value: (s: S) => string | undefined;
  clear: P;
  italic?: boolean;
}

/** A string filter's value, or `undefined` when it is unset or empty. */
const setOrNone = (v: string | undefined): string | undefined => (v === "" ? undefined : v);

/** The chips for every filter that is set, in table order. A `value` of
 *  `undefined` is "not set"; every reader above also treats an empty string
 *  (`?surface=`) as not set, as the hand-written `if (props.x)` lists did. */
export function chipsOf<S, P>(
  table: readonly FilterDescriptor<S, P>[],
  state: S,
  navigate: (patch: P) => void,
): FilterChip[] {
  const chips: FilterChip[] = [];
  for (const d of table) {
    const v = d.value(state);
    if (v === undefined) continue;
    chips.push({ k: d.k, v, italic: d.italic, onRemove: () => navigate(d.clear) });
  }
  return chips;
}

/** The one patch that clears every filter in the table. */
export function resetPatchOf<S, P>(table: readonly FilterDescriptor<S, P>[]): P {
  return Object.assign({}, ...table.map((d) => d.clear)) as P;
}

/** The POS chip's label, read from the dropdown's own option list so the
 *  chip and the control that set it name the class the same way (#892).
 *  "all" keeps its short form: the option's "(incl. function words)" gloss
 *  is for the dropdown, not a chip. A value the dropdown does not list (a
 *  hand-typed URL) falls back to the raw tag, lower-cased. */
export function posChipLabel(pos: string): string {
  if (pos === "all") return "all";
  return POS_OPTIONS.find((o) => o.value === pos)?.label ?? pos.toLowerCase();
}

/** The index page (F1). freq is one chip over two fields. */
export const INDEX_FILTERS: readonly FilterDescriptor<IndexNavPatch, IndexNavPatch>[] = [
  {
    k: "letter",
    value: (s) => setOrNone(s.letter),
    clear: { letter: undefined },
  },
  {
    k: "POS",
    value: (s) => (s.pos ? posChipLabel(s.pos) : undefined),
    clear: { pos: undefined },
  },
  {
    k: "freq",
    value: (s) =>
      s.freqMin === undefined && s.freqMax === undefined
        ? undefined
        : `${s.freqMin?.toLocaleString() ?? "1"}–${s.freqMax?.toLocaleString() ?? "∞"}`,
    clear: { freqMin: undefined, freqMax: undefined },
  },
  { k: "q", value: (s) => (s.q ? `"${s.q}"` : undefined), clear: { q: undefined } },
];

/** What the lemma page's filters read: the three filters, plus the
 *  language their case and number labels are written in. */
export interface DetailFilterState {
  lang: string;
  caseFilter?: string;
  numberFilter?: string;
  surface?: string;
}

/** The patch the lemma page's filters write. */
export type DetailFilterPatch = Pick<DetailFilterState, "caseFilter" | "numberFilter" | "surface">;

/** The lemma page (F2). Case and number read in the lemma's language. */
export const DETAIL_FILTERS: readonly FilterDescriptor<DetailFilterState, DetailFilterPatch>[] = [
  {
    k: "case",
    value: (s) => (s.caseFilter ? (caseLabelFor(s.lang)[s.caseFilter] ?? s.caseFilter) : undefined),
    clear: { caseFilter: undefined },
  },
  {
    k: "num",
    value: (s) =>
      s.numberFilter ? (numberLabelFor(s.lang)[s.numberFilter] ?? s.numberFilter) : undefined,
    clear: { numberFilter: undefined },
  },
  {
    k: "surface",
    value: (s) => setOrNone(s.surface),
    clear: { surface: undefined },
    italic: true,
  },
];
