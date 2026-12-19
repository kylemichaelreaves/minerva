// One removable filter chip: an optional kicker, a value and a × button.
// Shared by the index page's active-filter strip, the lemma page's
// applied-filters card, and the filter bar's author and work scope chips
// (#893). Each used to be its own copy, in TSX and in CSS, and they had
// drifted apart.

import { For, Show } from "solid-js";

export function RemovableChip(props: {
  /** The small uppercase kicker (`POS`, `case`). Scope chips have none. */
  k?: string;
  v: string;
  /** Hover text for the value; set it where `clip` may cut the value. */
  title?: string;
  /** The value is a word form, set in serif italics. Only those are. */
  italic?: boolean;
  /** Cap the chip's width and ellipsise the value, for long work titles. */
  clip?: boolean;
  /** Defaults to `Remove <k>: <v>`. */
  ariaLabel?: string;
  onRemove: () => void;
}) {
  return (
    <span class={["conc-chip", { "conc-chip--clip": props.clip }]}>
      <Show when={props.k}>{(k) => <span class="k">{k()}</span>}</Show>
      <span class={["v", { italic: props.italic }]} title={props.title}>
        {props.v}
      </span>
      <button
        type="button"
        class="x"
        aria-label={props.ariaLabel ?? `Remove ${props.k}: ${props.v}`}
        onClick={(e) => {
          // The chip can sit inside something clickable; removing a filter
          // must not also activate that.
          e.stopPropagation();
          props.onRemove();
        }}
      >
        ×
      </button>
    </span>
  );
}

/** Scope chips: one clipped, italic chip per selected author or work. */
export function ScopeChips(props: { items: string[]; onRemove: (item: string) => void }) {
  return (
    <Show when={props.items.length > 0}>
      <span class="fbar-work-chips">
        <For each={props.items}>
          {(item) => (
            <RemovableChip
              v={item}
              title={item}
              italic
              clip
              ariaLabel={`Remove ${item} from the scope`}
              onRemove={() => props.onRemove(item)}
            />
          )}
        </For>
      </span>
    </Show>
  );
}
