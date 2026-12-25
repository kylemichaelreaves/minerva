// Word-lookup state machine. Single-click on a non-term word fires
// both the lemma-cache lookup (for the rail's "word info" panel) and a
// translation request through the supplied callback. The hook also
// owns the in-text lemma highlight set so a fast subsequent click
// cancels both fetches together.

import { createSignal, onCleanup, type Accessor } from "solid-js";
import { fetchLemmaHighlights, fetchWordLookup } from "~/api/readerApi";
import { errorMessage, isAbortError } from "~/utils/util";
import type { LemmaHighlights, WorkRange } from "~/utils/types";
import type { WordInfoState } from "~/Reader/types";

const SAMPLES_PAGE_SIZE = 10;

export interface WordLookupApi {
  wordInfo: () => WordInfoState;
  lemmaHighlights: () => LemmaHighlights | null;
  onWordClick: (
    word: string,
    chunkId: string,
    offset: number,
    lineEl: Element | null,
  ) => void;
  loadMoreSamples: () => void;
  /** Abort and reset to idle. */
  reset: () => void;
}

export interface WordLookupProps {
  range: Accessor<WorkRange | null>;
  /** Translate request fired in parallel with the lemma lookup. The
   *  rail surfaces whichever piece arrives first. */
  onTranslateRequest: (source: string, ref: string) => void;
}

export function useWordLookup(props: WordLookupProps): WordLookupApi {
  const [wordInfo, setWordInfo] = createSignal<WordInfoState>({ kind: "idle" });
  const [lemmaHighlights, setLemmaHighlights] = createSignal<LemmaHighlights | null>(null);
  let wordInfoController: AbortController | undefined;
  let samplesController: AbortController | undefined;

  /** Highlight `lemma` in the text on screen. Shares the click's
   *  controller with the lookup that found the lemma. */
  async function highlightLemma(lemma: string, controller: AbortController): Promise<void> {
    // The visible window must match exactly the range loaded in the
    // reader stage.
    const r = props.range();
    if (!r || !lemma || controller.signal.aborted) return;
    try {
      const hls = await fetchLemmaHighlights(
        r.work_id,
        {
          lang: r.lang,
          from: r.offset,
          limit: r.limit,
          lemma,
        },
        controller.signal,
      );
      // If the controller was aborted between the await
      // resolving and this assignment, the next click already
      // cleared lemmaHighlights — overwriting it with a stale
      // result is the only failure mode. Cheap to ignore.
      // The narrowing from the pre-await `!aborted` guard makes
      // the linter think this re-check is always truthy; it
      // can't see that the signal flips externally mid-await.
      // eslint-disable-next-line @typescript-eslint/no-unnecessary-condition
      if (wordInfoController === controller && !controller.signal.aborted) {
        setLemmaHighlights(hls);
      }
    } catch {
      // Aborted by a later click, or failed. Highlight is best-effort:
      // a failure here just leaves the in-text highlight off. The rail
      // still has the primary word-info content.
    }
  }

  function onWordClick(
    word: string,
    chunkId: string,
    offset: number,
    lineEl: Element | null,
  ) {
    const numText = lineEl?.querySelector(".num")?.textContent ?? "";
    const ref = numText.trim() || "—";
    props.onTranslateRequest(word, ref);
    wordInfoController?.abort();
    samplesController?.abort();
    const controller = new AbortController();
    wordInfoController = controller;
    setWordInfo({ kind: "loading" });
    setLemmaHighlights(null);
    void (async () => {
      try {
        const info = await fetchWordLookup(
          chunkId,
          offset,
          { samplesLimit: SAMPLES_PAGE_SIZE, samplesOffset: 0 },
          controller.signal,
        );
        if (wordInfoController === controller) {
          setWordInfo({ kind: "ready", info, loadingMore: false });
        }
        // Kick off the in-text highlight fetch once we know the
        // lemma. Same controller so a fast subsequent click cancels
        // both fetches together.
        await highlightLemma(info.lemma, controller);
      } catch (err) {
        if (isAbortError(err)) return;
        const message = errorMessage(err);
        if (wordInfoController === controller) {
          setWordInfo({ kind: "error", message });
        }
      }
    })();
  }

  async function loadMoreSamplesInternal() {
    const current = wordInfo();
    if (current.kind !== "ready") return;
    if (current.info.next_samples_offset === null) return;
    if (current.loadingMore) return;
    // We re-use the same chunk_id+offset the initial click resolved
    // against (the lemma is what we actually filter on; the
    // chunk+offset just anchors the lemma lookup, and any sample's
    // coords work for that).
    const sample = current.info.samples[0];
    if (sample === undefined) return;
    const lemma = current.info.lemma;
    samplesController?.abort();
    const controller = new AbortController();
    samplesController = controller;
    setWordInfo({ ...current, loadingMore: true });
    try {
      const next = await fetchWordLookup(
        sample.chunk_id,
        sample.surface_start,
        {
          samplesLimit: SAMPLES_PAGE_SIZE,
          samplesOffset: current.info.next_samples_offset,
        },
        controller.signal,
      );
      const merged = wordInfo();
      if (merged.kind !== "ready" || merged.info.lemma !== lemma) return;
      setWordInfo({
        kind: "ready",
        loadingMore: false,
        info: {
          ...merged.info,
          samples: [...merged.info.samples, ...next.samples],
          next_samples_offset: next.next_samples_offset,
        },
      });
    } catch (err) {
      if (isAbortError(err)) return;
      const merged = wordInfo();
      if (merged.kind !== "ready" || merged.info.lemma !== lemma) return;
      setWordInfo({ ...merged, loadingMore: false });
    }
  }

  function loadMoreSamples() {
    void loadMoreSamplesInternal();
  }

  function reset() {
    wordInfoController?.abort();
    samplesController?.abort();
    wordInfoController = undefined;
    samplesController = undefined;
    setWordInfo({ kind: "idle" });
    setLemmaHighlights(null);
  }

  onCleanup(() => {
    wordInfoController?.abort();
    samplesController?.abort();
  });

  return { wordInfo, lemmaHighlights, onWordClick, loadMoreSamples, reset };
}
