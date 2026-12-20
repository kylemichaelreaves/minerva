import { describe, it, expect, beforeEach, afterEach, vi, type MockedFunction } from "vitest";
import { LANDING_PROMPT_RE } from "~/components/cards/landingPrompts";
import { render, screen, waitFor } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import App from "~/App";
import { _resetToastsForTesting } from "~/utils/apiError";
import { okResponse } from "./helpers/testRouting";
import { must } from "./helpers/must";

let fetchMock: MockedFunction<typeof fetch>;

function withHash<T>(hash: string, fn: () => T): T {
  const prev = window.location.hash;
  window.history.replaceState(null, "", hash || "#");
  try {
    return fn();
  } finally {
    window.history.replaceState(null, "", prev || "#");
  }
}

describe("<App />", () => {
  beforeEach(() => {
    localStorage.clear();
    _resetToastsForTesting();
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      if (url.includes("/api/conversations")) {
        if (url.endsWith("/thread-1")) {
          return Promise.resolve(
            okResponse({
              id: "thread-1",
              title: "Virtue",
              dominant: "P",
              created_at: 1,
              updated_at: 2,
              messages: [
                {
                  role: "user",
                  content: "What is virtue?",
                  created_at: 2,
                  dominant: null,
                  abstained: null,
                  citations: [],
                },
              ],
            }),
          );
        }
        return Promise.resolve(
          okResponse({
            conversations: [
              {
                id: "thread-1",
                title: "Virtue",
                dominant: "P",
                created_at: 1,
                updated_at: 2,
              },
            ],
          }),
        );
      }
      if (url.includes("/api/works")) {
        return Promise.resolve(okResponse({ works: [] }));
      }
      return Promise.resolve(okResponse({}));
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    delete document.body.dataset.mobileDrawer;
  });

  it("renders the landing shell on #/", async () => {
    withHash("#/", () => {
      render(() => <App />);
    });
    await waitFor(() => {
      expect(screen.getByPlaceholderText(LANDING_PROMPT_RE)).toBeInTheDocument();
    });
    expect(document.querySelector(".app")).not.toBeNull();
    expect(document.querySelector(".toasts")).not.toBeNull();
    expect(document.querySelector(".sidebar-head")).not.toBeNull();
  });

  it("hydrates a conversation route", async () => {
    withHash("#/c/thread-1", () => {
      render(() => <App />);
    });
    await waitFor(() => {
      expect(screen.getByText("What is virtue?")).toBeInTheDocument();
    });
  });

  // #851: the document scrolls the thread, so the window's `scroll` drives the
  // topbar and stick-to-bottom (the layout itself is in chatScroll.spec.ts).
  describe("following the thread through the window (#851)", () => {
    function scrollWindowTo(y: number, scrollHeight = 4000) {
      Object.defineProperty(window, "scrollY", { value: y, configurable: true });
      Object.defineProperty(document.documentElement, "scrollHeight", {
        value: scrollHeight,
        configurable: true,
      });
      window.dispatchEvent(new Event("scroll"));
    }
    afterEach(() => {
      Reflect.deleteProperty(window, "scrollY");
      Reflect.deleteProperty(document.documentElement, "scrollHeight");
    });

    async function openThread() {
      const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);
      withHash("#/c/thread-1", () => {
        render(() => <App />);
      });
      await waitFor(() => {
        expect(screen.getByText("What is virtue?")).toBeInTheDocument();
      });
      return scrollTo;
    }

    it("marks the topbar scrolled from the window, and clears it at the top", async () => {
      await openThread();
      const topbar = () => must(document.querySelector(".topbar"));
      scrollWindowTo(400);
      await waitFor(() => expect(topbar()).toHaveClass("scrolled"));
      scrollWindowTo(0);
      await waitFor(() => expect(topbar()).not.toHaveClass("scrolled"));
    });

    it("pins the window to the bottom as the thread grows", async () => {
      const scrollTo = await openThread();
      await waitFor(() => expect(scrollTo).toHaveBeenCalledWith(0, expect.any(Number)));
    });

    it("ignores window scrolls while the thread is not on screen", async () => {
      withHash("#/", () => {
        render(() => <App />);
      });
      await screen.findByPlaceholderText(LANDING_PROMPT_RE);
      scrollWindowTo(400);
      await new Promise((r) => setTimeout(r, 0));
      expect(document.querySelector(".topbar.scrolled")).toBeNull();
    });
  });

  it("mounts the request-timing surface on #/metrics", async () => {
    withHash("#/metrics", () => {
      render(() => <App />);
    });
    // The generic `okResponse({})` fallback in this file's fetch mock
    // answers `/api/metrics/summary` with no `rows` key, which exercises
    // the same "nothing recorded yet" path `MetricsPanel.test.tsx` covers
    // directly — this test's job is only the routing wire-up: that
    // `#/metrics` reaches `MetricsRoute` through `AppRoutes`'s new
    // `<Match>`, not the panel's own behavior.
    await waitFor(() => {
      expect(screen.getByText("Observability")).toBeInTheDocument();
    });
  });

  it("opens the delete dialog from the sidebar", async () => {
    withHash("#/", () => {
      render(() => <App />);
    });
    await waitFor(() => {
      expect(document.querySelectorAll(".history-delete").length).toBeGreaterThan(0);
    });
    fireEvent.click(must(document.querySelector(".history-delete")));
    expect(screen.getByText("Delete this conversation?")).toBeInTheDocument();
  });

  it("opens the mobile drawer when matchMedia reports mobile", async () => {
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("max-width: 768px"),
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }));

    withHash("#/c/thread-1", () => {
      render(() => <App />);
    });
    await waitFor(() => {
      expect(screen.getByText("What is virtue?")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Open menu" }));
    expect(document.body.dataset.mobileDrawer).toBe("open");

    // #990: the scrim was a focusable <button> with no name, so a keyboard or
    // screen-reader user landed on an unnamed control. It is a pointer-only
    // affordance — the drawer's own "Close menu" button is the named way out —
    // so it leaves the tab order and the accessibility tree, and still closes
    // the drawer on a tap.
    expect(screen.queryAllByRole("button", { name: "" })).toEqual([]);
    const scrim = must(document.querySelector<HTMLElement>(".mobile-scrim"));
    expect(scrim.tabIndex).toBe(-1);
    fireEvent.click(scrim);
    expect(document.body.dataset.mobileDrawer).toBeUndefined();
  });
});
