import { createMemo } from "solid-js";
import type { JSX } from "@solidjs/web";
import type { useConversations } from "~/features/conversations/conversationsCtrl";
import type { useReader } from "~/Reader/readerCtrl";
import { surfaceOf, type Route, type Surface, type useRouting } from "~/routing";
import { useMobileShell, type MobilePanel } from "~/components/shell/MobileShellContext";

export interface MobileTopBarConfigInput {
  routing: ReturnType<typeof useRouting>;
  reader: ReturnType<typeof useReader>;
  conversations: ReturnType<typeof useConversations>;
  conversationTitle: () => string | null;
  readerWorkInfo: () => { author: string; title: string } | null;
}

interface Bar {
  title: JSX.Element;
  action?: JSX.Element;
  /** The sheet the action opens. */
  panel?: MobilePanel;
}

/** The full-page surfaces: each owns its bar outright, even over a Reader
 *  retained underneath it (#348). Typed over every surface but the three
 *  decided below, so a new surface fails tsc here rather than falling
 *  through to the chat bar — which is what `#/metrics` did before it had a
 *  branch (#883). */
type PageSurface = Exclude<Surface, "landing" | "chat" | "reader">;

const PAGE_BARS: Record<PageSurface, (route: Route) => Bar> = {
  concordance: (r) => ({
    title:
      r.kind === "concordance-lemma" ? (
        <>
          <em>{r.lemma}</em> · concordance
        </>
      ) : (
        "Concordance"
      ),
  }),
  network: () => ({ title: "Network", action: <>Filters</>, panel: "filters" }),
  refs: () => ({ title: "Cross-references", action: <>Filters</>, panel: "filters" }),
  // No action: metrics has no filter sheet and no conversation to search.
  metrics: () => ({ title: "Observability" }),
};

const isPageSurface = (s: Surface): s is PageSurface => s in PAGE_BARS;

export function useMobileTopBarConfig(input: MobileTopBarConfigInput): {
  title: JSX.Element;
  action: JSX.Element | undefined;
  onAction: (() => void) | undefined;
} {
  const shell = useMobileShell();

  // Landing, chat and the Reader are decided by the Reader's mode rather
  // than the route kind: a Reader can be showing over a chat route.
  const readerBar = (): Bar => {
    const info = input.readerWorkInfo();
    const title = info ? (
      <>
        {info.author} · <em>{info.title}</em>
      </>
    ) : (
      <em>Reader</em>
    );
    return { title, action: <>Aa</>, panel: "reader-settings" };
  };

  const chatBar = (): Bar => {
    const title = input.conversationTitle() ?? <em>Chat</em>;
    if (input.conversations.showLanding()) return { title };
    return {
      title,
      action: <span aria-label="Search within conversation">⌕</span>,
      panel: "thread-search",
    };
  };

  const bar = createMemo<Bar>(() => {
    const route = input.routing.route();
    const surface = surfaceOf(route);
    if (isPageSurface(surface)) return PAGE_BARS[surface](route);
    return input.reader.mode() === "reader" ? readerBar() : chatBar();
  });

  // One handler that reads the panel when it is called, so it never holds a
  // stale one; `onAction` is undefined exactly when the bar has no action.
  const openPanel = () => {
    const { panel } = bar();
    if (panel !== undefined) shell.openMobilePanel(panel);
  };

  return {
    get title() {
      return bar().title;
    },
    get action() {
      return bar().action;
    },
    get onAction() {
      return bar().panel === undefined ? undefined : openPanel;
    },
  };
}
