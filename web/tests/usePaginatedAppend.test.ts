// @vitest-environment node
import { describe, it, expect, vi } from "vitest";
import { createRoot, createSignal } from "solid-js";
import { usePaginatedAppend } from "~/hooks/usePaginatedAppend";

const flush = (): Promise<void> => Promise.resolve();

// The hook is created inside a synchronous root (its effect needs an owner);
// the test body then drives it from outside, the way event handlers do.
function setup(items: number[]) {
  return createRoot((dispose) => {
    const [data, setData] = createSignal<{ items: number[] } | null>({ items });
    const api = usePaginatedAppend<number, string>(() => data());
    const first = () => data()?.items ?? [];
    return { api, first, setData, dispose };
  });
}

describe("usePaginatedAppend", () => {
  it("concatenates first page with appended items", async () => {
    const { api, first, dispose } = setup([1, 2]);
    expect(api.rows(first())).toEqual([1, 2]);
    expect(api.hasMore(first(), 5)).toBe(true);

    const fetchPage = vi.fn(() => Promise.resolve({ items: [3, 4] }));
    await api.loadMore(first(), fetchPage);
    await flush();

    expect(fetchPage).toHaveBeenCalledWith(2, expect.any(AbortSignal));
    expect(api.rows(first())).toEqual([1, 2, 3, 4]);
    dispose();
  });

  it("resets extra rows when first page data changes", async () => {
    const { api, first, setData, dispose } = setup([1]);
    await api.loadMore(first(), () => Promise.resolve({ items: [2] }));
    await flush();
    expect(api.rows(first())).toEqual([1, 2]);

    setData({ items: [10] });
    await flush();
    await flush();

    expect(api.rows(first())).toEqual([10]);
    dispose();
  });

  it("clears appending when filter changes mid-flight", async () => {
    const { api, first, setData, dispose } = setup([1]);
    let resolvePage: ((value: { items: number[] }) => void) | undefined;
    const fetchPage = vi.fn(
      () =>
        new Promise<{ items: number[] }>((resolve) => {
          resolvePage = resolve;
        }),
    );
    void api.loadMore(first(), fetchPage);
    await flush();
    expect(api.appending()).toBe(true);

    setData({ items: [10] });
    await flush();
    expect(api.appending()).toBe(false);

    resolvePage?.({ items: [99] });
    await flush();
    expect(api.rows(first())).toEqual([10]);
    dispose();
  });

  // #905: keyset paging. The ledger pages by `next_before`, which an offset
  // cannot express, so it used to hand-roll this hook's reset and abort
  // machinery, and missed one of its reset triggers (#881).
  describe("by cursor", () => {
    it("starts from the first page's cursor, then follows each page's own", async () => {
      const { api, first, dispose } = setup([1, 2]);
      const fetchPage = vi
        .fn<
          (cursor: string, signal: AbortSignal) => Promise<{ items: number[]; next: string | null }>
        >()
        .mockResolvedValueOnce({ items: [3], next: "b" })
        .mockResolvedValueOnce({ items: [4], next: null });

      expect(api.hasMoreAfter("a")).toBe(true);
      await api.loadMoreAfter("a", fetchPage);
      await flush();
      expect(fetchPage).toHaveBeenLastCalledWith("a", expect.any(AbortSignal));

      await api.loadMoreAfter("a", fetchPage);
      await flush();
      expect(fetchPage).toHaveBeenLastCalledWith("b", expect.any(AbortSignal));
      expect(api.rows(first())).toEqual([1, 2, 3, 4]);

      // The last page said there is nothing older.
      expect(api.hasMoreAfter("a")).toBe(false);
      await api.loadMoreAfter("a", fetchPage);
      expect(fetchPage).toHaveBeenCalledTimes(2);
      dispose();
    });

    it("has nothing more when the first page has no cursor", async () => {
      const { api, dispose } = setup([1]);
      const fetchPage = vi.fn(() => Promise.resolve({ items: [2], next: null }));
      expect(api.hasMoreAfter(null)).toBe(false);
      await api.loadMoreAfter(null, fetchPage);
      expect(fetchPage).not.toHaveBeenCalled();
      dispose();
    });

    it("forgets the followed cursor when the first page changes", async () => {
      const { api, first, setData, dispose } = setup([1]);
      await api.loadMoreAfter("a", () => Promise.resolve({ items: [2], next: "b" }));
      await flush();

      setData({ items: [10] });
      await flush();
      await flush();

      const fetchPage = vi.fn(() => Promise.resolve({ items: [11], next: null }));
      await api.loadMoreAfter("z", fetchPage);
      await flush();
      expect(fetchPage).toHaveBeenCalledWith("z", expect.any(AbortSignal));
      expect(api.rows(first())).toEqual([10, 11]);
      dispose();
    });
  });
});
