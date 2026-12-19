// A failed Concordance fetch, on either page (#894). A missing lemma cache
// gets its own explainer; anything else shows the server's reason and, when
// the page can refetch, a retry. Only the index page offered one before.

import { Show } from "solid-js";
import type { JSX } from "@solidjs/web";
import { ConcEmpty, LemmaCacheEmpty } from "~/Concordance/components/ConcEmpty";

/** The server names the missing cache in its message; there is no code. */
export function isLemmaCacheError(error: string): boolean {
  return error.toLowerCase().includes("lemma cache");
}

/** The retry control: a real button styled as an inline link, so it is
 *  keyboard-reachable (#726). */
export function RetryButton(props: { onClick: () => void }) {
  return (
    <button type="button" class="conc-btn conc-link" onClick={() => props.onClick()}>
      retry
    </button>
  );
}

export function ConcFetchError(props: {
  error: string;
  lang: string;
  /** The generic failure's heading, e.g. "Couldn't load occurrences". */
  title: string;
  /** The lemma-cache explainer's body and footer, which differ per page. */
  cacheBody: JSX.Element;
  cacheFooter: JSX.Element;
  onRetry?: () => void;
}) {
  return (
    <Show
      when={isLemmaCacheError(props.error)}
      fallback={
        <ConcEmpty icon="!" title={props.title}>
          <div>{props.error}</div>
          <Show when={props.onRetry}>
            {(retry) => (
              <div style={{ "margin-top": "10px" }}>
                <RetryButton onClick={() => retry()()} />
              </div>
            )}
          </Show>
        </ConcEmpty>
      }
    >
      <LemmaCacheEmpty
        lang={props.lang}
        title="No lemma cache"
        body={props.cacheBody}
        footer={props.cacheFooter}
      />
    </Show>
  );
}
