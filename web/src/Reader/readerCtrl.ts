// Reader mode controller. Two responsibilities:
//
//   1. Derive `readerWork` from the route (when `route.kind === 'reader'`).
//   2. Drive `switchMode('chat' | 'reader')` from the sidebar tabs —
//      remember the last-opened work in localStorage so Chat → Read
//      returns to the same passage, or fall back to the first work
//      from `/api/works`.

import { createEffect, createSignal } from "solid-js";
import { listWorks } from "~/api/readerApi";
import { keepsReaderAlive } from "~/routes/routeUtils";
import { slugify } from "~/slug";
import { apiError } from "~/utils/apiError";
import { STORAGE_KEYS, readJson, readString, writeJson, writeString } from "~/utils/storage";
import type { RoutingApi } from "~/routing";
import type { AppMode } from "~/features/Sidebar";
import type { Work } from "~/utils/types";

interface ReaderLocation {
  /** Title SLUG, mirroring the route (#602) — not the title. The canonical
   *  title is not knowable from here; it arrives with the range response. */
  workSlug: string;
  sourceLang?: string;
  /** Author slug. Disambiguates same-titled works (Luther 1912 vs 1545). */
  authorSlug?: string;
  focusChunkId?: string;
  /** Term-card open state mirrored from the URL (`?term=<id>`). When
   *  set, the Reader resumes the popover on next paint. */
  openTermId?: number;
}

const STORAGE_KEY = STORAGE_KEYS.lastReader;
// Remember the most recently active chat conversation so `switchMode("chat")`
// from Reader can drop the user back into the thread they were in. Without
// this, every Reader → Chat round-trip would dump the user onto the
// landing screen even though they came from a specific conversation.
const CONV_STORAGE_KEY = STORAGE_KEYS.lastConversation;

/** A remembered Reader location: slugs since #602, raw titles under
 *  `workId`/`author` before it. Every field present must be a string. */
type StoredReader = Partial<
  Record<"workSlug" | "workId" | "authorSlug" | "author" | "sourceLang", string>
>;

function isStoredReader(v: unknown): v is StoredReader {
  if (typeof v !== "object" || v === null) return false;
  const fields = ["workSlug", "workId", "authorSlug", "author", "sourceLang"] as const;
  return fields.every((f) => {
    const value: unknown = (v as Record<string, unknown>)[f];
    return value === undefined || typeof value === "string";
  });
}

export interface ReaderApi {
  /** Current reader location from the route, or null when in chat. */
  readerWork: () => ReaderLocation | null;
  /** The reader location to keep RENDERING while the route has stepped out
   *  to a side route that should not tear the Reader down (#348) — the
   *  concordance today. Equal to `readerWork()` on a reader route, holds the
   *  last one while `keepsReaderAlive` is true, and null everywhere else.
   *
   *  Deliberately in memory only, and deliberately NOT sourced from the
   *  `minerva:last-reader` key `switchMode` reads. That key is a session-long
   *  bookmark; this is "the passage you are standing in right now". Sourcing
   *  it from storage would mount a hidden Reader — and refetch its window —
   *  behind a concordance opened cold from the top nav, which is an entry
   *  point with nothing to come back to. */
  retainedWork: () => ReaderLocation | null;
  /** "chat" / "reader" derived from the route — used by the sidebar tabs. */
  mode: () => AppMode;
  /** Switch view. Reads `localStorage` for the last reader location;
   *  falls back to the first work returned by `/api/works`.  */
  switchMode: (target: AppMode) => Promise<void>;
  /** Open the reader directly at a specific chunk — used when the user
   *  clicks a citation locator in marginalia. */
  openAtChunk: (workTitle: string, sourceLang: string | undefined, chunkId: string) => void;
  /** All available works from `/api/works`. Populated lazily the first
   *  time Reader mode is entered. */
  works: () => Work[];
  /** Trigger the lazy single-flight `/api/works` load (no-op once
   *  populated). Lets the chat scope picker fill the works list without
   *  entering Reader mode. */
  ensureWorks: () => Promise<void>;
  /** The full Work for the current reader location, or null. Resolves
   *  the route's work string + lang against the `works()` list — used to
   *  seed the chat scope chip when leaving the Reader.
   *
   *  Returns null while `works()` is still loading; use `resolveWork` for the
   *  case where that matters (#428). */
  currentWork: () => Work | null;
  /** Resolve a reader location to its Work, awaiting the lazy works list if
   *  needed. Resolves null on no match or a failed fetch, never rejects. */
  resolveWork: (loc: ReaderLocation) => Promise<Work | null>;
  /** Navigate to a specific work in Reader mode. */
  openWork: (work: Work) => void;
  /** Open / close the term-card for the current reader URL. Writing
   *  null clears `?term=…`; writing an id sets it. The Reader's local
   *  open-card signal is driven from this URL state on next paint. */
  setOpenTermId: (id: number | null) => void;
  /** Grow a one-segment reader URL to `#/r/<authorSlug>/<titleSlug>` in
   *  place, once the loaded range has named the author (#611). A no-op on a
   *  route that already carries an author, or is not the reader. */
  growAuthorSlug: (authorSlug: string) => void;
}

export function useReader(routing: RoutingApi, abortChat: () => void): ReaderApi {
  const [works, setWorks] = createSignal<Work[]>([]);
  let worksFetchInflight: Promise<void> | null = null;
  let worksLoaded = false;

  const readerWork = (): ReaderLocation | null => {
    const r = routing.route();
    return r.kind === "reader"
      ? {
          workSlug: r.workSlug,
          sourceLang: r.sourceLang,
          authorSlug: r.authorSlug,
          focusChunkId: r.focusChunkId,
          openTermId: r.openTermId,
        }
      : null;
  };

  const mode = (): AppMode => (readerWork() ? "reader" : "chat");

  // Hold the reader location across a step-out, drop it on anything else.
  // A signal rather than a derivation because the whole point is to remember
  // a value the route no longer carries.
  const [retainedWork, setRetainedWork] = createSignal<ReaderLocation | null>(null);
  createEffect(
    () => ({ loc: readerWork(), keepAlive: keepsReaderAlive(routing.route()) }),
    ({ loc, keepAlive }) => {
      if (loc) {
        setRetainedWork(loc);
        return;
      }
      if (!keepAlive) setRetainedWork(null);
    },
  );

  /** Match a reader location against a loaded works list. */
  const matchWork = (loc: ReaderLocation, list: Work[]): Work | null =>
    list.find(
      (w) =>
        slugify(w.work) === loc.workSlug &&
        (loc.sourceLang == null || w.lang === loc.sourceLang) &&
        (loc.authorSlug == null || slugify(w.author) === loc.authorSlug),
    ) ?? null;

  const currentWork = (): Work | null => {
    const loc = readerWork();
    if (!loc) return null;
    return matchWork(loc, works());
  };

  /** Resolve a reader location to its `Work`, **awaiting the works list** if it
   *  has not arrived yet.
   *
   *  `currentWork()` is synchronous and reads `works()`, which is populated
   *  lazily — while the Reader itself renders straight off the route. So a
   *  reader who opened a work by URL and left again inside the `/api/works`
   *  round-trip got `null`, and both Reader exits collapse a null lookup to "no
   *  scope": the work was dropped, silently (#428).
   *
   *  Retaining the last resolved `Work` would not have fixed that — in the cold
   *  case nothing has ever resolved, so there is nothing to retain. Awaiting
   *  the existing single-flight loader is what actually closes it. Callers use
   *  this as a *late* fallback: seed synchronously from `currentWork()` when it
   *  can answer, navigate immediately either way, and let this fill the scope in
   *  a moment later. Nothing blocks on it, so an exit keypress stays instant.
   *
   *  Resolves `null` rather than rejecting when the list cannot be fetched — an
   *  exit gesture must not become an unhandled rejection, and "no scope" is the
   *  correct outcome when the corpus is unreachable. */
  async function resolveWork(loc: ReaderLocation): Promise<Work | null> {
    const warm = matchWork(loc, works());
    if (warm) return warm;
    await ensureWorks();
    return matchWork(loc, works());
  }

  function openAtChunk(workTitle: string, sourceLang: string | undefined, chunkId: string) {
    abortChat();
    // No author to slugify — a citation locator carries a title and a chunk.
    // The one-segment URL self-heals: the range response names the author and
    // the Reader replaces up to the canonical pair.
    routing.navigate({
      kind: "reader",
      workSlug: slugify(workTitle),
      sourceLang,
      focusChunkId: chunkId,
    });
  }

  function openWork(work: Work) {
    abortChat();
    routing.navigate({
      kind: "reader",
      workSlug: slugify(work.work),
      sourceLang: work.lang,
      authorSlug: slugify(work.author),
    });
  }

  // Lazy single-flight loader. Avoid hammering `/api/works` on every
  // sidebar render — only fetch the first time the user enters Reader.
  //
  // Gated on a plain flag rather than `works().length`: the mode effect below
  // calls this from its apply phase, which is untracked, and a non-empty list
  // is all the signal read was checking for. A failed or empty load leaves it
  // false so the next entry retries, as before.
  function ensureWorks() {
    if (worksLoaded || worksFetchInflight) return worksFetchInflight ?? Promise.resolve();
    worksFetchInflight = (async () => {
      try {
        const list = await listWorks();
        setWorks(list);
        worksLoaded = list.length > 0;
      } catch (err) {
        console.warn("failed to load works for reader", err);
        apiError("Couldn't load the works list. Is the server running?");
      } finally {
        worksFetchInflight = null;
      }
    })();
    return worksFetchInflight;
  }
  createEffect(
    () => mode(),
    (m) => {
      if (m === "reader") void ensureWorks();
    },
  );

  async function switchMode(target: AppMode) {
    if (target === mode()) return;
    abortChat();
    if (target === "chat") {
      // Restore the last conversation if we have one. If the stored id
      // points at a deleted conversation, the hydration path in
      // `conversationsCtrl` falls back gracefully (404 → landing).
      const lastConv = readString(CONV_STORAGE_KEY);
      if (lastConv) {
        routing.navigate({ kind: "conversation", id: lastConv });
        return;
      }
      routing.navigate({ kind: "landing" });
      return;
    }
    // target === 'reader': open the most recently visited work, or
    // pick a sensible default (first Greek-language work; fall back to
    // the first listed work; fail loudly only if there are no works).
    // Blobs written before #602 hold RAW TITLES under `workId`/`author`;
    // newer ones hold slugs. `slugify` is idempotent, so reading both
    // fields and folding whatever is there covers both without a
    // migration — and without stranding a returning user on the fallback
    // work because their bookmark predates the URL change. A blob that is
    // not JSON, or not this shape, reads as nothing remembered.
    const stored = readJson(STORAGE_KEY, isStoredReader);
    const workSlug = stored?.workSlug ?? stored?.workId;
    if (stored && workSlug) {
      const rawAuthor = stored.authorSlug ?? stored.author;
      routing.navigate({
        kind: "reader",
        workSlug: slugify(workSlug),
        sourceLang: stored.sourceLang,
        authorSlug: rawAuthor ? slugify(rawAuthor) : undefined,
      });
      return;
    }
    try {
      await ensureWorks();
      const all = works();
      if (all.length === 0) {
        console.warn("No works available — corpus index may be empty.");
        apiError("No works in the corpus index yet.");
        return;
      }
      const greek = all.find((w) => w.lang === "grc");
      const pick = greek ?? all[0];
      if (pick === undefined) return;
      routing.navigate({
        kind: "reader",
        workSlug: slugify(pick.work),
        sourceLang: pick.lang,
        authorSlug: slugify(pick.author),
      });
    } catch (err) {
      console.warn("failed to fetch works for reader", err);
      apiError("Couldn't load the works list.");
    }
  }

  // Remember the last reader location so Read → Chat → Read returns
  // to the same passage. Cleared only by explicit user navigation.
  createEffect(readerWork, (r) => {
    if (r) writeJson(STORAGE_KEY, r);
  });

  // Mirror the last-conversation id whenever the route lands on one,
  // so Reader → Chat can return to it. Deletions in `conversationsCtrl`
  // also clear this key (see `deleteConversation` handler there).
  createEffect(routing.route, (r) => {
    if (r.kind === "conversation") writeString(CONV_STORAGE_KEY, r.id);
  });

  function setOpenTermId(id: number | null) {
    const r = routing.route();
    if (r.kind !== "reader") return;
    // Build the next route by spreading the current reader fields and
    // overwriting openTermId. Using `undefined` (not 0) tells
    // routeHash to omit the param entirely.
    routing.navigate({
      ...r,
      openTermId: id ?? undefined,
    });
  }

  // `growAuthorSlug` is called from the Reader's effect apply phase, which is
  // untracked — so it only records the author, and this effect reads the route
  // in its compute. The request is consumed on the very next run whatever the
  // outcome, so an author can never be grafted onto a later route.
  const [pendingAuthor, setPendingAuthor] = createSignal<string | null>(null);
  createEffect(
    () => ({ route: routing.route(), authorSlug: pendingAuthor() }),
    ({ route: r, authorSlug }) => {
      if (authorSlug === null) return;
      setPendingAuthor(null);
      // Only a one-segment reader route grows. A route that already names an
      // author is left alone, and so is anything that is not the reader — a
      // retained Reader behind the concordance (#348) reports its range too.
      if (r.kind !== "reader" || r.authorSlug !== undefined) return;
      // `replace`, not `navigate`: the one-segment form is the same location
      // under a less readable name, not a step the back button should revisit.
      routing.replace({ ...r, authorSlug });
    },
  );

  function growAuthorSlug(authorSlug: string) {
    setPendingAuthor(authorSlug);
  }

  return {
    readerWork,
    retainedWork,
    mode,
    currentWork,
    resolveWork,
    switchMode,
    openAtChunk,
    works,
    ensureWorks,
    openWork,
    setOpenTermId,
    growAuthorSlug,
  };
}
