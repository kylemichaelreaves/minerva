// Active-filter chip strip with per-chip remove and a global reset, above
// the leaderboard on the index page (F1). Each chip is a `{ k, v, onRemove }`
// triple; the strip shows a live result count when one is passed. The lemma
// page's applied-filters card is its own markup, with the same chip (#893).

import { For, Show } from "solid-js";
import { RemovableChip } from "~/Concordance/components/RemovableChip";

export interface ActiveChip {
  /** Short label shown in the chip's kicker (e.g. ``POS``, ``case``). */
  k: string;
  /** The active value (e.g. ``noun``, ``Nom``). */
  v: string;
  onRemove: () => void;
}

export function ActiveFilterStrip(props: {
  items: ActiveChip[];
  /** Total result count after filtering — surfaced so users can see
   *  the cost of narrowing/broadening at a glance. */
  count?: number;
  countLabel?: string;
  onReset: () => void;
}) {
  return (
    <Show when={props.items.length > 0}>
      <div class="afs">
        <span class="afs-lab">Active · {props.items.length}</span>
        <For each={props.items}>
          {(it) => <RemovableChip k={it.k} v={it.v} onRemove={it.onRemove} />}
        </For>
        <Show when={props.count !== undefined}>
          <span class="afs-ct">
            <b>{props.count?.toLocaleString()}</b> {props.countLabel ?? "results"}
          </span>
        </Show>
        <button type="button" class="afs-reset" onClick={() => props.onReset()}>
          ↺ reset all
        </button>
      </div>
    </Show>
  );
}
