import { createEffect, createSignal, type Accessor } from "solid-js";
import { errorMessage } from "~/utils/util";

/** One page fetched by cursor, and the cursor of the page after it (`null`
 *  when there is none). */
export interface CursorPage<T, C> {
  items: T[];
  next: C | null;
}

export interface PaginatedAppendApi<T, C = never> {
  extraRows: () => T[];
  rows: (firstPage: T[]) => T[];
  hasMore: (firstPage: T[], total: number) => boolean;
  appending: () => boolean;
  appendError: () => string | null;
  loadMore: (
    firstPage: T[],
    fetchPage: (offset: number, signal: AbortSignal) => Promise<{ items: T[] }>,
  ) => Promise<void>;
  /** Keyset mode (#905): whether a page exists after the last one loaded.
   *  `firstNext` is the first page's own cursor, used until a page has been
   *  appended; after that the cursor the last page returned is. */
  hasMoreAfter: (firstNext: C | null) => boolean;
  loadMoreAfter: (
    firstNext: C | null,
    fetchPage: (cursor: C, signal: AbortSignal) => Promise<CursorPage<T, C>>,
  ) => Promise<void>;
}

/**
 * Appends pages after a first page that the caller fetches.
 * Resets extra rows whenever `firstPageData` changes (filter change).
 *
 * Two ways to ask for the next page: by offset (`loadMore`), or by a cursor
 * the server hands back (`loadMoreAfter`, #905). The cursor is what a table
 * that grows at the top needs: a row arriving between two fetches shifts
 * every offset, and the reader sees the same row twice.
 */
export function usePaginatedAppend<T, C = never>(
  firstPageData: Accessor<unknown>,
): PaginatedAppendApi<T, C> {
  const [extraRows, setExtraRows] = createSignal<T[]>([]);
  const [appending, setAppending] = createSignal(false);
  const [appendError, setAppendError] = createSignal<string | null>(null);
  let generation = 0;
  let inFlight: AbortController | null = null;
  // The cursor the last appended page returned; `undefined` until a page has
  // been appended, so the first page's own cursor is used. Kept as a plain
  // variable for the fetch decision (a Solid 2 read returns the old value
  // until the write flushes, see `loadMore`) and as a signal for `hasMore`.
  let followed: C | null | undefined;
  const [followedSignal, setFollowedSignal] = createSignal<C | null | undefined>(undefined);

  // `defer: true` skips the initial run: the first page arriving for the
  // first time is not a filter change, and must not reset anything.
  createEffect(
    () => firstPageData(),
    () => {
      generation += 1;
      // Cancel any page fetch still in flight for the previous filter set
      // so it doesn't waste a round-trip or briefly flash stale rows
      // before the generation guard discards it (issue #62).
      inFlight?.abort();
      inFlight = null;
      setExtraRows([]);
      setAppendError(null);
      setAppending(false);
      followed = undefined;
      setFollowedSignal(undefined);
    },
    { defer: true },
  );

  const rows = (firstPage: T[]): T[] => [...firstPage, ...extraRows()];

  const hasMore = (firstPage: T[], total: number): boolean =>
    rows(firstPage).length < total;

  /** Fetch one page and append it, unless the first page changed meanwhile.
   *  Returns the page, or `undefined` when nothing was appended. */
  async function runAppend<P extends { items: T[] }>(
    fetch: (signal: AbortSignal) => Promise<P>,
  ): Promise<P | undefined> {
    // The re-entrancy guard reads the plain `inFlight`, not `appending()`: a
    // sentinel can fire several times in one task, and a Solid 2 signal read
    // returns the old value until the write flushes, so `appending()` would
    // still be false for the second call and stack a duplicate page fetch.
    // `inFlight` is non-null exactly while `appending` is true.
    if (inFlight !== null) return undefined;
    const gen = generation;
    const controller = new AbortController();
    inFlight = controller;
    setAppending(true);
    setAppendError(null);
    try {
      const res = await fetch(controller.signal);
      if (gen !== generation) return undefined;
      setExtraRows((cur) => [...cur, ...res.items]);
      return res;
    } catch (err) {
      // A filter change aborts the request and bumps the generation;
      // the gen check swallows that expected rejection.
      if (gen !== generation) return undefined;
      setAppendError(errorMessage(err));
      return undefined;
    } finally {
      if (inFlight === controller) inFlight = null;
      // Unconditional: the generation bump on a filter change doesn't
      // touch `appending`, so a gen-gated reset left it stuck true
      // whenever a filter changed mid-flight — every later loadMore()
      // early-returned and pagination was dead until remount.
      setAppending(false);
    }
  }

  async function loadMore(
    firstPage: T[],
    fetchPage: (offset: number, signal: AbortSignal) => Promise<{ items: T[] }>,
  ): Promise<void> {
    const offset = rows(firstPage).length;
    await runAppend((signal) => fetchPage(offset, signal));
  }

  const hasMoreAfter = (firstNext: C | null): boolean => {
    const next = followedSignal();
    return (next === undefined ? firstNext : next) !== null;
  };

  async function loadMoreAfter(
    firstNext: C | null,
    fetchPage: (cursor: C, signal: AbortSignal) => Promise<CursorPage<T, C>>,
  ): Promise<void> {
    const cursor = followed === undefined ? firstNext : followed;
    if (cursor === null) return;
    const page = await runAppend((signal) => fetchPage(cursor, signal));
    if (page === undefined) return;
    followed = page.next;
    setFollowedSignal(() => page.next);
  }

  return {
    extraRows,
    rows,
    hasMore,
    appending,
    appendError,
    loadMore,
    hasMoreAfter,
    loadMoreAfter,
  };
}
