// The Concordance's mobile filter affordances, shared by the index page and
// the lemma page (#894): the floating "≡ Filters" button that opens the
// shared filters sheet, and the sheet's footer. Each page had its own copy.

import { Show } from "solid-js";

/** The floating button, with a badge counting the active filters. */
export function ConcFilterFab(props: { count: number; onOpen: () => void }) {
  return (
    <button type="button" class="conc-fab" onClick={() => props.onOpen()}>
      ≡ Filters
      <Show when={props.count > 0}>
        <span class="badge">{props.count}</span>
      </Show>
    </button>
  );
}

/** The sheet's footer: reset everything (and close), or close on the count. */
export function ConcSheetFoot(props: {
  /** The result count as displayed, e.g. `1,204` or `—` while loading. */
  total: string;
  /** What the count counts: `lemmas`, `occurrences`. */
  noun: string;
  onReset: () => void;
  onClose: () => void;
}) {
  return (
    <div class="conc-mob-sheet-foot">
      <button
        type="button"
        class="conc-btn reset"
        onClick={() => {
          props.onReset();
          props.onClose();
        }}
      >
        ↺ Reset all
      </button>
      <button type="button" class="conc-btn done" onClick={() => props.onClose()}>
        <b>{props.total}</b> {props.noun} →
      </button>
    </div>
  );
}
