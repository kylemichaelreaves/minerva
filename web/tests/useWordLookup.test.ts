import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createRoot, flush } from "solid-js";
import { fetchLemmaHighlights, fetchWordLookup } from "~/api/readerApi";
import { useWordLookup } from "~/Reader/useWordLookup";
import type { WordLookup } from "~/api/types/reader";
import type { LemmaHighlights, WorkRange } from "~/utils/types";
import { must } from "./helpers/must";

vi.mock("~/api/readerApi", () => ({
  fetchWordLookup: vi.fn(),
  fetchLemmaHighlights: vi.fn(),
}));

const lookup = vi.mocked(fetchWordLookup);
const highlights = vi.mocked(fetchLemmaHighlights);

const RANGE = { work_id: 7, lang: "grc", offset: 40, limit: 20 } as WorkRange;
const info = (lemma: string) => ({ lemma, samples: [] }) as unknown as WordLookup;
const hits = (lemma: string) => ({ lemma }) as unknown as LemmaHighlights;
const abortError = () => new DOMException("aborted", "AbortError");

let dispose: () => void = () => undefined;

function setup(range: WorkRange | null = RANGE) {
  const onTranslateRequest = vi.fn();
  const api = createRoot((d) => {
    dispose = d;
    return useWordLookup({ range: () => range, onTranslateRequest });
  });
  return { api, onTranslateRequest };
}

/** Let the mocked fetches settle, then commit the signal writes. */
async function settle() {
  await new Promise((r) => setTimeout(r, 0));
  flush();
}

beforeEach(() => {
  lookup.mockReset();
  highlights.mockReset();
});
afterEach(() => {
  dispose();
});

describe("useWordLookup", () => {
  it("shows the word's info, then highlights its lemma in the loaded range", async () => {
    lookup.mockResolvedValue(info("λόγος"));
    highlights.mockResolvedValue(hits("λόγος"));
    const { api, onTranslateRequest } = setup();

    api.onWordClick("λόγον", "c1", 3, null);
    flush();
    expect(api.wordInfo()).toEqual({ kind: "loading" });
    await settle();

    expect(onTranslateRequest).toHaveBeenCalledWith("λόγον", "—");
    expect(api.wordInfo()).toEqual({ kind: "ready", info: info("λόγος"), loadingMore: false });
    expect(api.lemmaHighlights()).toEqual(hits("λόγος"));
    const [workId, args] = must(highlights.mock.calls[0]);
    expect(workId).toBe(7);
    expect(args).toEqual({ lang: "grc", from: 40, limit: 20, lemma: "λόγος" });
  });

  it("asks for no highlights without a loaded range or a lemma", async () => {
    lookup.mockResolvedValue(info("λόγος"));
    setup(null).api.onWordClick("λόγον", "c1", 3, null);
    await settle();
    dispose();

    lookup.mockResolvedValue(info(""));
    const { api } = setup();
    api.onWordClick("λόγον", "c1", 3, null);
    await settle();

    expect(api.wordInfo().kind).toBe("ready");
    expect(highlights).not.toHaveBeenCalled();
  });

  it("keeps the word info when the highlight request fails or is aborted", async () => {
    lookup.mockResolvedValue(info("λόγος"));
    const { api } = setup();
    for (const err of [new Error("boom"), abortError()]) {
      highlights.mockRejectedValueOnce(err);
      api.onWordClick("λόγον", "c1", 3, null);
      await settle();
      expect(api.wordInfo().kind).toBe("ready");
      expect(api.lemmaHighlights()).toBeNull();
    }
  });

  it("reports a failed lookup, but not an aborted one", async () => {
    const { api } = setup();
    lookup.mockRejectedValueOnce(new Error("boom"));
    api.onWordClick("λόγον", "c1", 3, null);
    await settle();
    expect(api.wordInfo()).toEqual({ kind: "error", message: "boom" });

    lookup.mockRejectedValueOnce(abortError());
    api.onWordClick("λόγον", "c1", 3, null);
    await settle();
    expect(api.wordInfo()).toEqual({ kind: "loading" });
  });

  it("drops the answers of a click that a later click replaced", async () => {
    let answerFirst: (w: WordLookup) => void = () => undefined;
    lookup.mockImplementationOnce(() => new Promise((r) => (answerFirst = r)));
    lookup.mockResolvedValueOnce(info("second"));
    highlights.mockResolvedValue(hits("second"));
    const { api } = setup();

    api.onWordClick("one", "c1", 0, null);
    api.onWordClick("two", "c1", 4, null);
    await settle();
    answerFirst(info("first"));
    await settle();

    expect(api.wordInfo()).toMatchObject({ kind: "ready", info: { lemma: "second" } });
    expect(highlights).toHaveBeenCalledTimes(1);
  });

  it("drops highlights that arrive after a later click", async () => {
    let answerFirst: (h: LemmaHighlights) => void = () => undefined;
    lookup.mockResolvedValue(info("λόγος"));
    highlights.mockImplementationOnce(() => new Promise((r) => (answerFirst = r)));
    highlights.mockResolvedValueOnce(hits("second"));
    const { api } = setup();

    api.onWordClick("one", "c1", 0, null);
    await settle();
    api.onWordClick("two", "c1", 4, null);
    await settle();
    answerFirst(hits("first"));
    await settle();

    expect(api.lemmaHighlights()).toEqual(hits("second"));
  });
});
