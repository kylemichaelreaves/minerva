import { Match, Show, Switch, createEffect, createMemo, createSignal, onSettled } from "solid-js";
import SurfaceErrorBoundary from "~/routes/SurfaceErrorBoundary";
import { SuspendedSubtreeProvider } from "~/hooks/suspendedSubtree";
import { ChatRoute } from "~/routes/ChatRoute";
import { ConcordanceRoute } from "~/routes/ConcordanceRoute";
import { MetricsRoute } from "~/routes/MetricsRoute";
import { NetworkRoute } from "~/routes/NetworkRoute";
import { ReaderRoute } from "~/routes/ReaderRoute";
import { RefsRoute } from "~/routes/RefsRoute";
import type { RouteContextProps } from "~/routes/types";
import type { useConversations } from "~/features/conversations/conversationsCtrl";
import type { useReader } from "~/Reader/readerCtrl";
import type { useRouting } from "~/routing";
import type { useTheme } from "~/theme";

export interface AppRoutesProps {
  routing: ReturnType<typeof useRouting>;
  conversations: ReturnType<typeof useConversations>;
  reader: ReturnType<typeof useReader>;
  themeApi: ReturnType<typeof useTheme>;
  scrolled: boolean;
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (v: boolean | ((c: boolean) => boolean)) => void;
  conversationTitle: () => string | null;
  onRefs: () => boolean;
  onNetwork: () => boolean;
  onConcordance: () => boolean;
  openSourceInReader: (workTitle: string, chunkId: string) => void;
  onScrollChange: (scrolled: boolean) => void;
  marginNotes: boolean;
}

export function AppRoutes(props: AppRoutesProps) {
  const [canFollowThread, setCanFollowThread] = createSignal<(() => boolean) | null>(null);
  const [stickToBottom, setStickToBottom] = createSignal(true);
  const NEAR_BOTTOM_PX = 80;

  const streamTail = createMemo(() => {
    const msgs = props.conversations.messages();
    const last = msgs.at(-1);
    if (last?.role === "minerva" && last.streaming) return last.streamText ?? "";
    return "";
  });

  // The DOCUMENT is the thread's scroller, not `.scroll` (#851): nothing in
  // the shell bounds `.scroll`'s height (`.app` is `min-height: 100vh` on
  // desktop, `100dvh` on phones), so it grows to its content and never emits
  // `scroll`. Both the autoscroll and the listeners therefore follow the
  // window, and act only while the chat route says its thread may be
  // followed — the window also scrolls under the Reader, the side routes and
  // a landing flight.
  const threadShown = () => canFollowThread()?.() === true;

  // Compute subscribes to everything that grows the thread, and to whether
  // it may be followed — so a reply that arrived during a landing flight is
  // caught up on when the flight lands. Apply pins the page to the bottom
  // unless the user has scrolled away from it.
  createEffect(
    () => {
      props.conversations.messages();
      props.conversations.thinking();
      streamTail();
      return stickToBottom() && threadShown();
    },
    (follow) => {
      if (!follow) return;
      queueMicrotask(() => {
        if (threadShown()) window.scrollTo(0, document.documentElement.scrollHeight);
      });
    },
  );

  onSettled(() => {
    const onScroll = () => {
      if (!threadShown()) return;
      const doc = document.documentElement;
      const dist = doc.scrollHeight - window.scrollY - doc.clientHeight;
      setStickToBottom(dist < NEAR_BOTTOM_PX);
      props.onScrollChange(window.scrollY > 4);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  });

  // `ctx` copies stable controller bundles + functions (created once in
  // AppShell) into the route context; the reactive scalars are wrapped as
  // accessors below. The bundle/function/constant reads are stable
  // references, so the solid/reactivity warnings they trigger are false
  // positives — hence the block disable.
  /* eslint-disable solid/reactivity */
  const ctx: RouteContextProps = {
    routing: props.routing,
    conversations: props.conversations,
    reader: props.reader,
    themeApi: props.themeApi,
    // Accessor functions, not plain booleans — reading `props.scrolled`
    // here would freeze the value at mount (ctx is built once), so
    // consumers call these to stay reactive. Same pattern as
    // `conversationTitle` below.
    scrolled: () => props.scrolled,
    sidebarCollapsed: () => props.sidebarCollapsed,
    setSidebarCollapsed: props.setSidebarCollapsed,
    conversationTitle: props.conversationTitle,
    openSourceInReader: props.openSourceInReader,
    onScrollChange: props.onScrollChange,
    marginNotes: props.marginNotes,
    followThread: (canFollow) => setCanFollowThread(() => canFollow),
  };
  /* eslint-enable solid/reactivity */

  // The Reader lives OUTSIDE the switch (#348). As a peer `<Match>` it was
  // destroyed by every side route that matched ahead of it, and #342 fixed
  // only the fourth such case, the syntax overlay — which is not a branch
  // here at all, but a layer `App` mounts outside `<main>` over whatever this
  // renders.
  //
  // `retainedWork` keeps a location to render while the route has stepped out
  // to a concordance; it is null on the destinations (network, refs) and on a
  // concordance reached cold, so those release the Reader as before. `hidden`
  // keeps the retained Reader off the screen and `inert` keeps it out of the
  // tab order — a mounted Reader under a full-page view is still focusable,
  // and before this it was unreachable only because it had been destroyed.
  // The wrapper is `display: contents` so `.main`'s flex column still sees
  // `.reader` as its own child.
  const readerShowing = () => props.reader.mode() === "reader";
  return (
    <>
      <Show when={props.reader.readerWork() ?? props.reader.retainedWork()}>
        {/* `inert` and `hidden` are both boolean attributes in Solid 2:
            present when true, removed when false. See `App.tsx`. */}
        <div class="reader-keepalive" hidden={!readerShowing()} inert={!readerShowing()}>
          {/* Above `ReaderRoute`, not inside the Reader's JSX: hooks called in
              the Reader's own component body (`useTermCard`, its two
              `useEscape`s) resolve `useContext` against the provider that is
              already above them at that point, and a provider nested inside
              the Reader's returned tree would be invisible to them. Scoped to
              this wrapper so the concordance rendered in the sibling `<Switch>`
              below reads the default and stays live (#352). */}
          <SuspendedSubtreeProvider suspended={() => !readerShowing()}>
            {/* Per-surface boundaries (#426). Inside the provider, so a Reader
                failure does not tear down the suspended-subtree context the
                sibling concordance depends on (#352). */}
            <SurfaceErrorBoundary label="The reader">
              <ReaderRoute {...ctx} />
            </SurfaceErrorBoundary>
          </SuspendedSubtreeProvider>
        </div>
      </Show>
      {/* `mode()` is `readerWork() ? "reader" : "chat"`, so this is exactly the
          condition the removed `<Match>` used — without it the switch would
          fall through to `ChatRoute` and render the chat under the Reader. */}
      <Show when={!readerShowing()}>
        <Switch
          fallback={
            <SurfaceErrorBoundary label="Chat">
              <ChatRoute {...ctx} />
            </SurfaceErrorBoundary>
          }
        >
          <Match when={props.onConcordance()}>
            <SurfaceErrorBoundary label="The concordance">
              <ConcordanceRoute {...ctx} />
            </SurfaceErrorBoundary>
          </Match>
          <Match when={props.onNetwork()}>
            <SurfaceErrorBoundary label="The network view">
              <NetworkRoute {...ctx} />
            </SurfaceErrorBoundary>
          </Match>
          <Match when={props.onRefs()}>
            <SurfaceErrorBoundary label="Cross-references">
              <RefsRoute {...ctx} />
            </SurfaceErrorBoundary>
          </Match>
          {/* Single-kind route (no drilldown siblings the way network/refs
              have), so it's matched directly off `route().kind` rather than
              through an `onMetrics` prop threaded from `App.tsx` — nothing
              else in THIS switch needs it. That is not the same as "no
              cross-cutting concern" (an earlier version of this comment
              claimed that, and it was wrong): `useMobileTopBarConfig` has
              its own `onMetrics`, wired from `App.tsx`, so the mobile top
              bar shows "Observability" instead of falling through to the
              chat title/search action — a review caught it falling through
              before this was added. */}
          <Match when={props.routing.route().kind === "metrics"}>
            <SurfaceErrorBoundary label="Observability">
              <MetricsRoute {...ctx} />
            </SurfaceErrorBoundary>
          </Match>
        </Switch>
      </Show>
    </>
  );
}
