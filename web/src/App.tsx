// App composition root. Wires composables into layout; routes live in AppRoutes.

import { createEffect, createMemo, createSignal, Show } from "solid-js";
import Sidebar from "~/features/Sidebar";
import ConfirmDialog from "~/components/primitives/ConfirmDialog";
import MobileTopBar from "~/components/shell/MobileTopBar";
import { AppRoutes } from "~/AppRoutes";
import SurfaceErrorBoundary from "~/routes/SurfaceErrorBoundary";
import { SyntaxLayer } from "~/routes/SyntaxLayer";
import { MobileShellProvider, useMobileShell } from "~/components/shell/MobileShellContext";
import { useMobileTopBarConfig } from "~/hooks/useMobileTopBarConfig";
import "~/styles/mobile.css";
import "~/styles/mobile-sheet.css";
import Toasts from "~/components/primitives/Toasts";
import { useTheme } from "~/theme";
import { isDrilldown, surfaceOf, useRouting } from "~/routing";
import { useConversations } from "~/features/conversations/conversationsCtrl";
import { useReader } from "~/Reader/readerCtrl";
import { slugify } from "~/slug";
import type { AccentKey } from "~/utils/types";

const ACCENT_KEY: AccentKey = "oxblood";
const MARGIN_NOTES = true;

export default function App() {
  return (
    <MobileShellProvider>
      {/* The outermost net (#426). Each route carries its own boundary in
          `AppRoutes`, which is what keeps the sidebar and nav alive when one
          surface fails; this one exists for everything those cannot cover —
          the shell itself, the mobile chrome, a throw in `AppShell`'s own
          setup — so the worst case is a message with a retry rather than a
          blank page. Before either existed, the app mounted no
          `ErrorBoundary` at all and a single throw during render left
          whatever was on screen frozen where it stood. */}
      <SurfaceErrorBoundary label="Minerva">
        <AppShell />
      </SurfaceErrorBoundary>
    </MobileShellProvider>
  );
}

function AppShell() {
  const themeApi = useTheme(ACCENT_KEY);
  const routing = useRouting();
  const conversations = useConversations(routing);
  const reader = useReader(routing, conversations.abortInflight);
  const { isMobile } = useMobileShell();

  const openSourceInReader = (workTitle: string, chunkId: string) => {
    reader.openAtChunk(workTitle, undefined, chunkId);
  };

  const [sidebarCollapsed, setSidebarCollapsed] = createSignal(false);
  const [scrolled, setScrolled] = createSignal(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = createSignal(false);

  createEffect(
    () => isMobile() && mobileDrawerOpen(),
    (open) => {
      if (open) {
        document.body.dataset.mobileDrawer = "open";
      } else {
        delete document.body.dataset.mobileDrawer;
      }
    },
  );

  // Escape closes the open drawer, and only the drawer (#1000). The routes
  // behind it answer Escape from bubble-phase `window` listeners — the chat's
  // return to the landing, the Reader's exit — which `useEscape`'s
  // `preventDefault` does not stop, so the drawer listens in the capture
  // phase and stops the press there. It stands down while the delete dialog,
  // the one thing the drawer can open, is up: that dialog takes the first
  // press and the drawer the next.
  createEffect(
    () => isMobile() && mobileDrawerOpen() && conversations.deleteTarget() === null,
    (live) => {
      if (!live) return;
      const onKey = (e: KeyboardEvent) => {
        if (e.key !== "Escape") return;
        e.preventDefault();
        e.stopImmediatePropagation();
        setMobileDrawerOpen(false);
      };
      window.addEventListener("keydown", onKey, { capture: true });
      return () => {
        window.removeEventListener("keydown", onKey, { capture: true });
      };
    },
  );

  createEffect(
    () => routing.route(),
    () => { setMobileDrawerOpen(false); },
    { defer: true },
  );

  const conversationTitle = createMemo<string | null>(() => {
    const id = conversations.activeId();
    if (!id) return null;
    const h = conversations.history().find((x) => x.id === id);
    return h ? h.title : null;
  });

  // Which surface the route renders on (#883): the network drilldowns share
  // the network surface, a lemma concordance the concordance one.
  const surface = createMemo(() => surfaceOf(routing.route()));
  // The syntax overlay is a modifier on the reader route, not a route of its
  // own (#342) — so the Reader stays mounted underneath it and keeps its
  // window, its scroll position and its card / rail / selection state. Full
  // bleed like the network drilldowns: it renders its own back bar, so the
  // mobile chrome steps aside the same way.
  const syntaxChunkId = createMemo(() => {
    const r = routing.route();
    return r.kind === "reader" ? r.syntaxChunkId : undefined;
  });
  const onSyntax = createMemo(() => syntaxChunkId() !== undefined);

  const readerWorkInfo = createMemo<{ author: string; title: string } | null>(
    () => {
      const loc = reader.readerWork();
      if (!loc) return null;
      const w = reader
        .works()
        .find(
          (x) =>
            slugify(x.work) === loc.workSlug &&
            (loc.sourceLang == null || x.lang === loc.sourceLang),
        );
      if (w) return { author: w.author, title: w.display_title };
      // The works list has not loaded yet, and the route carries no title to
      // fall back on (#602). The slug is the closest readable thing there is;
      // it is replaced the moment the list arrives.
      return { author: "", title: loc.workSlug };
    },
  );

  const topBar = useMobileTopBarConfig({
    routing,
    reader,
    conversations,
    conversationTitle: () => conversationTitle(),
    readerWorkInfo: () => readerWorkInfo(),
  });

  return (
    <div class="app">
      <Sidebar
        // Collapsing is a desktop choice; on a phone the sidebar is the
        // drawer and always renders in full. The signal is kept, so the
        // desktop layout comes back as the user left it (#898).
        collapsed={sidebarCollapsed() && !isMobile()}
        onToggle={() => setSidebarCollapsed((c) => !c)}
        history={conversations.history()}
        activeId={conversations.activeId()}
        onPick={conversations.pickHistory}
        onNew={conversations.newConversation}
        onRequestDelete={conversations.requestDelete}
        mode={reader.mode()}
        works={reader.works()}
        // Sidebar matches this against `w.work`, so it needs the TITLE the
        // route no longer carries. `currentWork()` resolves the slug against
        // the same works list the Sidebar is rendering, so it is available
        // exactly when the Sidebar can use it.
        activeWorkId={reader.currentWork()?.work ?? null}
        activeWorkLang={reader.readerWork()?.sourceLang}
        onPickWork={reader.openWork}
        onGoLanding={() => { routing.navigate({ kind: "landing" }); }}
        onCloseMobile={
          isMobile() ? () => setMobileDrawerOpen(false) : undefined
        }
        theme={isMobile() ? themeApi.theme() : undefined}
        onToggleTheme={
          isMobile() ? () => { themeApi.toggleTheme(); } : undefined
        }
      />
      <Show when={isMobile() && mobileDrawerOpen()}>
        {/* Pointer-only: out of the tab order and the accessibility tree. The
            drawer's labelled "Close menu" button is the keyboard and screen-
            reader way out; naming this one too would put two same-named
            controls side by side (#990). */}
        <button
          type="button"
          class="mobile-scrim"
          tabindex={-1}
          aria-hidden="true"
          onClick={() => setMobileDrawerOpen(false)}
        />
      </Show>
      {/* `inert` while the syntax layer is open. The Reader now survives that
          navigation, which is the point — but a mounted Reader under an opaque
          `position: fixed` overlay is still in the tab order, and before #342
          it was unreachable only because it had been destroyed. */}
      {/* Solid 2 sets `inert` as a boolean attribute (present/absent), which
          is what the browser's inert semantics key on. Solid 1 compiled it to
          `el.inert = …`, a no-op wherever the property is unimplemented, so
          this used `attr:inert` until that namespace was removed. */}
      <main class="main" inert={onSyntax()}>
        <Show
          when={
            isMobile() &&
            !conversations.showLanding() &&
            !isDrilldown(routing.route()) &&
            !onSyntax()
          }
        >
          {/* MobileTopBar is suppressed on the two Network drilldown
              routes — each renders its own "← Network" back bar. */}
          <MobileTopBar
            onOpenDrawer={() => setMobileDrawerOpen(true)}
            title={topBar.title}
            action={topBar.action}
            onAction={topBar.onAction}
          />
        </Show>
        <AppRoutes
          routing={routing}
          conversations={conversations}
          reader={reader}
          themeApi={themeApi}
          scrolled={scrolled()}
          sidebarCollapsed={sidebarCollapsed()}
          setSidebarCollapsed={setSidebarCollapsed}
          conversationTitle={conversationTitle}
          surface={surface}
          openSourceInReader={openSourceInReader}
          onScrollChange={setScrolled}
          marginNotes={MARGIN_NOTES}
        />
      </main>

      {/* Outside `<main>` on purpose: the shell above goes `inert` while this
          is open, and a layer nested inside it would go inert with it. */}
      <Show when={syntaxChunkId()}>
        {(chunkId) => <SyntaxLayer routing={routing} chunkId={chunkId()} />}
      </Show>

      <ConfirmDialog
        open={conversations.deleteTarget() !== null}
        title="Delete this conversation?"
        message="This can't be undone."
        confirmLabel="Delete"
        onConfirm={conversations.confirmDelete}
        onCancel={conversations.cancelDelete}
      />

      <Toasts />
    </div>
  );
}
