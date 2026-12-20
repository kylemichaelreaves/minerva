import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render } from "@solidjs/testing-library";
import { createSignal, flush } from "solid-js";
import { ChatRoute } from "~/routes/ChatRoute";
import type { RouteContextProps } from "~/routes/types";
import type { ChatScope } from "~/features/conversations/conversationsCtrl";
import { MobileShellProvider } from "~/components/shell/MobileShellContext";
import { FADE_MS } from "~/features/LandingTransition/flightMachine";
import { fakeMediaQueryList } from "./helpers/matchMedia";
import { okResponse } from "./helpers/testRouting";
import { must } from "./helpers/must";

// #974: while the chat returns to the landing, both scope pills — the chat
// composer's, which the user watches travel, and the landing's, hidden under
// it — show "All works", because "New conversation" clears the scope on
// arrival. That branch of ChatRoute's `shownScope` was reached only by the
// browser suite, so vitest (and the changed-line gate) counted it half-covered.
//
// The reduced-motion path is the one to drive: it holds the `fade` phase on a
// plain FADE_MS timer, with no Web Animations and no interrupt watch, so the
// phase is still up when the assertions run.

function chatRoute(scope: ChatScope, { landing = false } = {}) {
  const [showLanding, setShowLanding] = createSignal(landing);
  const [chatScope, setChatScope] = createSignal<ChatScope | null>(scope);
  const newConversation = vi.fn(() => {
    setChatScope(null);
    setShowLanding(true);
  });
  const props = {
    routing: { navigate: vi.fn() },
    conversations: {
      messages: () => [],
      thinking: () => false,
      hydrating: () => false,
      showLanding,
      chatScope,
      setChatScope,
      newConversation,
      startFromLanding: vi.fn(() => setShowLanding(false)),
      sendMessage: vi.fn(),
      pinnedChunkIds: () => new Set<string>(),
      togglePin: vi.fn(),
    },
    reader: {
      works: () => [],
      ensureWorks: () => Promise.resolve(),
      openAtChunk: vi.fn(),
      switchMode: vi.fn(),
    },
    themeApi: { theme: () => "light", toggleTheme: vi.fn() },
    scrolled: () => false,
    sidebarCollapsed: () => false,
    setSidebarCollapsed: vi.fn(),
    conversationTitle: () => "Virtue",
    openSourceInReader: vi.fn(),
    onScrollChange: vi.fn(),
    marginNotes: false,
  } as unknown as RouteContextProps;
  const { unmount } = render(() => (
    <MobileShellProvider>
      <ChatRoute {...props} />
    </MobileShellProvider>
  ));
  return { newConversation, unmount };
}

// By label, not by role: the return makes the chat composer `inert`, which
// takes its pill out of the accessibility tree while it is still on screen.
const pills = (label: string) => [...document.querySelectorAll(`[aria-label="${label}"]`)];

describe("ChatRoute's return to the landing (#974)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", (q: string) =>
      fakeMediaQueryList(q, q.includes("prefers-reduced-motion")),
    );
    vi.stubGlobal("fetch", () => Promise.resolve(okResponse({})));
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows 'All works' on both pills for the whole return, then navigates", () => {
    const { newConversation } = chatRoute({ workId: 7, title: "Meno" });
    flush();
    expect(pills("Scope: Meno")).toHaveLength(1);
    expect(document.querySelector(".landing")).toBeNull();

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    vi.advanceTimersByTime(0); // useUnclaimedEscape defers a tick
    flush();

    // Mid-return: the landing layer is up over the chat, the chat is still
    // mounted, nothing has navigated, and neither pill names the work.
    expect(document.documentElement.dataset.ltReturn).toBe("fade");
    expect(document.querySelector(".landing")).not.toBeNull();
    expect(document.querySelector(".composer")).not.toBeNull();
    expect(newConversation).not.toHaveBeenCalled();
    expect(pills("Scope: Meno")).toEqual([]);
    expect(pills("Scope: All works")).toHaveLength(2);

    vi.advanceTimersByTime(FADE_MS);
    flush();
    expect(newConversation).toHaveBeenCalledOnce();
    expect(document.documentElement.dataset.ltReturn).toBeUndefined();
  });

  // #999: leaving the route mid-flight — a sidebar pick, a link — disposes
  // ChatRoute, whose cleanup cancels both flights. Cancelling wrote the phase
  // signal from inside the disposal, which Solid's dev build refuses with a
  // throw, and the throw landed before the unstage: the route was gone and its
  // staging stayed on <html>.
  const staging = () => ({
    ltReturn: document.documentElement.dataset.ltReturn,
    style: document.documentElement.getAttribute("style") ?? "",
  });

  it("leaves nothing staged when the route unmounts mid-return", () => {
    const { unmount } = chatRoute({ workId: 7, title: "Meno" });
    flush();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    vi.advanceTimersByTime(0);
    flush();
    expect(staging().ltReturn).toBe("fade");

    expect(unmount).not.toThrow();
    expect(staging()).toEqual({ ltReturn: undefined, style: "" });
    expect(document.querySelector(".composer-wrap")).toBeNull();
  });

  it("leaves nothing staged when the route unmounts mid-lift", () => {
    const { unmount } = chatRoute({ workId: 7, title: "Meno" }, { landing: true });
    flush();
    const input = must(document.querySelector<HTMLTextAreaElement>(".landing-input"));
    input.value = "What is virtue?";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    flush();
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    flush();
    expect(staging().style).toContain("--lt-fade-d");

    expect(unmount).not.toThrow();
    expect(staging()).toEqual({ ltReturn: undefined, style: "" });
  });
});
