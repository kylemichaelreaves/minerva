// Persistent storage for saved translation highlights.
//
// The reader's drag-to-select → Translate → dismiss flow leaves a
// "saved underline marker" on the page. Without persistence those
// markers live only in the Reader's signal state and are gone on
// page reload. This module persists them per-work in localStorage
// so the user's annotation layer survives refreshes.
//
// The actual translations themselves are already cached server-side
// in `data/translations.sqlite` (see `src/minerva/translations.py`).
// What this module persists is which passages the user previously
// selected for translation — the metadata needed to re-render the
// underline marker AND to re-fire `/api/translate(source, ref)` when
// the user clicks it again (which then hits the server cache
// instantly).
//
// Storage shape: one key per work, JSON-serialized array of
// SavedHighlight. The key is the work TITLE. It used to also be what the
// Reader fetched with (`props.workId`), but since #602 the route carries a
// SLUG and the title arrives with the range response — Reader/index.tsx
// derives `workTitle()` from it and passes that here. Keeping the key on the
// title is what made that change need no data migration: every existing
// user's annotation layer is already filed under it. Per-work isolation keeps
// the localStorage entries small and lets us load only the relevant
// highlights on Reader mount.

import { STORAGE_KEYS, readJson, removeKey, writeJson } from "~/utils/storage";

const KEY_PREFIX = STORAGE_KEYS.highlightsPrefix;

/** One persisted highlight. `chunkId / start / end` locate the
 *  underline span on the page; `source / ref` are passed to
 *  `/api/translate` when the user clicks the saved marker to re-open
 *  the cached translation. */
export interface SavedHighlight {
  chunkId: string;
  start: number;
  end: number;
  source: string;
  ref: string;
}

function storageKey(workId: string): string {
  return `${KEY_PREFIX}${workId}`;
}

/** Read saved highlights for one work. Returns [] when nothing is
 *  stored or when the stored payload fails to parse (a stale entry
 *  from an older format shouldn't break the reader; the user can
 *  re-create highlights). */
export function loadHighlights(workId: string): SavedHighlight[] {
  const parsed = readJson(storageKey(workId), (v): v is unknown[] => Array.isArray(v));
  if (parsed === null) return [];
  // Defensive validation — drop entries that don't have the
  // shape we expect. Don't try to "repair" them; a bad entry is
  // forgotten silently.
  return parsed.filter(
    (x): x is SavedHighlight =>
      typeof x === "object" &&
      x !== null &&
      typeof (x as SavedHighlight).chunkId === "string" &&
      typeof (x as SavedHighlight).start === "number" &&
      typeof (x as SavedHighlight).end === "number" &&
      typeof (x as SavedHighlight).source === "string" &&
      typeof (x as SavedHighlight).ref === "string",
  );
}

/** Replace the full saved-highlight list for one work. Idempotent;
 *  call any time the in-memory list of saved markers changes. */
export function saveHighlights(
  workId: string,
  highlights: SavedHighlight[],
): void {
  // Storage failures are non-fatal (`utils/storage` drops them): the user
  // just won't get persistence this session.
  if (highlights.length === 0) {
    // Drop the key entirely when the list is empty — keeps the
    // localStorage namespace tidy across many works.
    removeKey(storageKey(workId));
    return;
  }
  writeJson(storageKey(workId), highlights);
}
