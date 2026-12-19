import type { APIRequestContext, Page } from "@playwright/test";
import { test, expect } from "./fixtures";
import { LANDING_PROMPT_RE } from "../../src/components/cards/landingPrompts";

// The landing → chat transition and the layout it lands in. `/api/chat` is
// routed per test: left pending by default, so the thread stays in its
// "thinking" state and nothing the server says can move the layout.

const QUESTION = "What does Hegel mean by the owl of Minerva?";

test.use({ viewport: { width: 1440, height: 900 } });

/** Leaves `/api/chat` pending, so the thread stays in "thinking". */
async function holdChat(page: Page) {
  await page.route("**/api/chat", () => {
    // Never fulfilled, on purpose.
  });
}

async function askFromLanding(page: Page, question = QUESTION) {
  await page.goto("/");
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill(question);
  await box.press("Enter");
}

async function expectTurnAlignedWithComposer(page: Page) {
  // At rest: mid-flight the composer is still translated and widening.
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  const inner = await page.locator(".turn-user-inner").boundingBox();
  const composer = await page.locator(".composer").boundingBox();
  if (!inner || !composer) throw new Error("turn or composer has no box");
  expect(Math.abs(inner.x - composer.x)).toBeLessThanOrEqual(1);
  expect(Math.abs(inner.width - composer.width)).toBeLessThanOrEqual(1);
}

test("user turn lines up with the composer", async ({ page }) => {
  await holdChat(page);
  await askFromLanding(page);

  const body = page.locator(".turn-user-inner .turn-body");
  await expect(body).toBeVisible();
  await expect(body).toHaveText(QUESTION);
  await expectTurnAlignedWithComposer(page);
});

for (const [label, viewport] of [
  ["desktop", { width: 1440, height: 900 }],
  ["phone", { width: 390, height: 844 }],
] as const) {
  test(`a user turn keeps the asker's line breaks on ${label} (#853)`, async ({ page }) => {
    // Both composers invite Shift+Enter; the thread must not throw the
    // breaks away (and the flight, which flies `pre-wrap`, must not reflow).
    await page.setViewportSize(viewport);
    await holdChat(page);
    await askFromLanding(page, "Line 1\nLine 2\nLine 3\nLine 4\nLine 5\nLine 6");
    const body = page.locator(".turn-user .turn-body");
    await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
    // Distinct line boxes of the text itself, so the phone bubble's padding
    // does not count as a line.
    const lines = await body.evaluate((el) => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size;
    });
    expect(lines).toBe(6);
  });
}

test("user turn still lines up once the page scrolls", async ({ page }) => {
  // Long enough to overflow the viewport. The document is the scroller
  // (#851), and `html` reserves its gutter (`scrollbar-gutter: stable`), so a
  // scrollbar must shift the thread and the composer alike.
  const long = Array.from({ length: 1500 }, (_, i) => `word${i}`).join(" ");
  await holdChat(page);
  await askFromLanding(page, long);

  await expect(page.locator(".turn-user-inner .turn-body")).toBeVisible();
  const overflows = await page.evaluate(
    () => document.documentElement.scrollHeight > document.documentElement.clientHeight,
  );
  expect(overflows).toBe(true);
  await expectTurnAlignedWithComposer(page);
});

// ---------- The transition itself ----------

interface GhostCounter {
  __ghosts: number;
}

/** Counts every `.lift-ghost` ever inserted, so a test can tell "never
 *  appeared" from "already gone" and "flew once" from "flew twice". */
async function countGhosts(page: Page) {
  await page.addInitScript(() => {
    const w = window as unknown as GhostCounter;
    w.__ghosts = 0;
    new MutationObserver((records) => {
      for (const r of records) {
        for (const n of r.addedNodes) {
          if (n instanceof HTMLElement && n.classList.contains("lift-ghost")) w.__ghosts += 1;
        }
      }
    }).observe(document, { childList: true, subtree: true });
  });
}

const ghostsInserted = (page: Page) =>
  page.evaluate(() => (window as unknown as GhostCounter).__ghosts);

/** Answers `/api/chat` immediately with a whole stream: meta (which moves
 *  the route to `#/c/c-e2e`), one delta, done. */
async function answerChatAtOnce(page: Page) {
  const sse = [
    'event: meta\ndata: {"conversation_id":"c-e2e","title":"Owl","citations":[],"abstained":false,"backend":"test"}\n\n',
    'event: delta\ndata: {"text":"Dusk falls."}\n\n',
    'event: done\ndata: {"response":"Dusk falls.","paragraphs":["Dusk falls."],"dominant":"P"}\n\n',
  ].join("");
  await page.route("**/api/chat", (route) =>
    route.fulfill({ status: 200, headers: { "content-type": "text/event-stream" }, body: sse }),
  );
}

const liftTiming = (page: Page) =>
  page.evaluate(() => document.documentElement.style.getPropertyValue("--lt-d"));

test("Begin lifts the question into the first turn", async ({ page }) => {
  await holdChat(page);
  await askFromLanding(page);

  const ghost = page.locator(".lift-ghost");
  await expect(ghost).toHaveText(QUESTION);
  await expect(page.locator(".landing.is-leaving")).toBeAttached();
  await expect(page.getByPlaceholder("Continue the enquiry…")).toBeFocused();

  await expect(ghost).toHaveCount(0, { timeout: 1500 });
  await expect(page.locator(".landing")).toHaveCount(0);
  await expect(page.locator(".turn-user-inner .turn-body")).toBeVisible();
  await expect(page.locator(".turn-user-inner .turn-body")).toHaveText(QUESTION);
  expect(await liftTiming(page)).toBe("");
  // Focus stays in the chat composer once the landing layer goes.
  await expect(page.getByPlaceholder("Continue the enquiry…")).toBeFocused();
});

test.describe("under reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("the landing crossfades and nothing flies", async ({ page }) => {
    await countGhosts(page);
    await holdChat(page);
    await askFromLanding(page);

    await expect(page.locator(".landing")).toHaveCount(0, { timeout: 600 });
    await expect(page.locator(".turn-user-inner .turn-body")).toHaveText(QUESTION);
    expect(await ghostsInserted(page)).toBe(0);
  });
});

test("a long question flies and lands whole", async ({ page }) => {
  // Twenty lines: taller than the landing textarea's 320px, so it scrolls.
  const long = Array.from({ length: 20 }, (_, i) => `Line ${i + 1} of a long question.`).join("\n");
  await holdChat(page);
  await askFromLanding(page, long);

  const ghost = page.locator(".lift-ghost");
  expect(await ghost.textContent()).toBe(long.trim());
  await expect(ghost).toHaveCount(0, { timeout: 1500 });
  await expect(page.locator(".turn-user-inner .turn-body")).toHaveText(long);
});

test("typing straight after Enter lands in the chat composer", async ({ page }) => {
  await holdChat(page);
  await askFromLanding(page);
  await page.keyboard.type("and Kant?");

  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  await expect(page.getByPlaceholder("Continue the enquiry…")).toHaveValue("and Kant?");
});

test("New conversation mid-flight cancels it cleanly", async ({ page }) => {
  // The server answers at once, so the route has moved to the conversation
  // and "New conversation" has somewhere to leave from. The case before the
  // stream's first event, where the route never moved, is the next test.
  await answerChatAtOnce(page);
  await askFromLanding(page);
  await expect(page).toHaveURL(/c-e2e/);
  await expect(page.locator(".lift-ghost")).toBeAttached();
  await page.getByRole("button", { name: "New conversation" }).click();

  // Read once, straight away (see the sidebar-pick test for why).
  const now = await page.evaluate(() => ({
    ghosts: document.querySelectorAll(".lift-ghost").length,
    leaving: document.querySelectorAll(".landing.is-leaving").length,
    timing: document.documentElement.style.getPropertyValue("--lt-d"),
  }));
  expect(now).toEqual({ ghosts: 0, leaving: 0, timing: "" });
  await expect(page.locator(".landing")).toBeVisible();
  // A fresh landing, not the one that just sent: Enter must not re-send.
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await expect(box).toHaveValue("");
  await expect(box).toBeFocused();
});

for (const exit of ["New conversation", "the brand"] as const) {
  test(`${exit} before any server event brings the landing back (#852)`, async ({ page }) => {
    // The server never answers, so the route is still the landing's own: a
    // first question has no conversation id until `meta` arrives.
    await holdChat(page);
    await askFromLanding(page);
    await expect(page.locator(".turn-user")).toHaveCount(1);
    await expect(page).toHaveURL(/#\/$/);
    if (exit === "New conversation") {
      await page.getByRole("button", { name: "New conversation" }).click();
    } else {
      await page.locator(".sidebar button").first().click();
    }
    await expect(page.getByPlaceholder(LANDING_PROMPT_RE)).toBeVisible();
    await expect(page.locator(".turn-user")).toHaveCount(0);
  });
}

test("picking another conversation mid-flight cancels it", async ({ page }) => {
  // One earlier conversation in the sidebar, served by stubs.
  const old = {
    id: "c-old",
    title: "Earlier enquiry",
    dominant: null,
    created_at: 1,
    updated_at: 1,
  };
  await page.route("**/api/conversations", (route) =>
    route.fulfill({ json: { conversations: [old] } }),
  );
  await page.route("**/api/conversations/c-old", (route) =>
    route.fulfill({
      json: {
        ...old,
        messages: [
          {
            role: "user",
            content: "An older question",
            created_at: 1,
            dominant: null,
            abstained: null,
            citations: [],
          },
        ],
      },
    }),
  );
  await holdChat(page);
  await askFromLanding(page);
  await expect(page.locator(".lift-ghost")).toBeAttached();
  await page.getByText("Earlier enquiry").click();

  await expect(page).toHaveURL(/c-old/);
  // Read once, straight away — not auto-retried: left alone the flight would
  // clear itself within ~850ms and a waiting assertion would pass anyway.
  const now = await page.evaluate(() => ({
    ghosts: document.querySelectorAll(".lift-ghost").length,
    landings: document.querySelectorAll(".landing").length,
    arriving: document.querySelectorAll(".thread.lt-arriving").length,
    timing: document.documentElement.style.getPropertyValue("--lt-d"),
  }));
  expect(now).toEqual({ ghosts: 0, landings: 0, arriving: 0, timing: "" });
  await expect(page.locator(".turn-user-inner .turn-body")).toHaveText("An older question");
});

test("a fast server: the reply shows mid-flight and nothing restarts", async ({ page }) => {
  await countGhosts(page);
  await answerChatAtOnce(page);
  await askFromLanding(page);

  await expect(page.getByText("Dusk falls.")).toBeVisible();
  // Still mid-flight: the reply was not held back by the animation.
  await expect(page.locator(".lift-ghost")).toHaveCount(1);
  await expect(page).toHaveURL(/c-e2e/);

  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  expect(await ghostsInserted(page)).toBe(1);
  await expect(page.locator(".turn-user-inner .turn-body")).toHaveText(QUESTION);
});

test("a multi-line question keeps its lines on the first frame", async ({ page }) => {
  // Shift+Enter line breaks: the ghost must lay out exactly like the
  // textarea it replaces, or the question visibly reflows on frame 0.
  const lines = Array.from({ length: 6 }, (_, i) => `Line ${i + 1}`).join("\n");
  await holdChat(page);
  await page.goto("/");
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill(lines);
  await page.evaluate(() => {
    (window as unknown as { __before: Set<Animation> }).__before = new Set(
      document.getAnimations(),
    );
  });
  await box.press("Enter");

  const heights = await page.evaluate(() => {
    const before = (window as unknown as { __before: Set<Animation> }).__before;
    for (const a of document.getAnimations()) {
      if (before.has(a)) continue;
      a.pause();
      a.currentTime = 0;
    }
    const ghost = document.querySelector<HTMLElement>(".lift-ghost");
    const ta = document.querySelector<HTMLTextAreaElement>(".landing-input");
    if (!ghost || !ta) throw new Error("no ghost or no landing textarea");
    const g = getComputedStyle(ghost);
    const t = getComputedStyle(ta);
    return {
      ghost: ghost.clientHeight - parseFloat(g.paddingTop) - parseFloat(g.paddingBottom),
      textarea: ta.scrollHeight - parseFloat(t.paddingTop) - parseFloat(t.paddingBottom),
    };
  });
  expect(Math.abs(heights.ghost - heights.textarea)).toBeLessThanOrEqual(1);
});

// ---------- Escape: back to the landing ----------

/** A settled one-turn chat: answered, the forward flight over. */
async function settledChat(page: Page) {
  await answerChatAtOnce(page);
  await askFromLanding(page);
  await expect(page.getByText("Dusk falls.")).toBeVisible();
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
}

/** Runs in the page. With `when`, null until that selector matches, so the
 *  check and the read happen in one frame. */
function snapshotReturn(when: string | null) {
  if (when !== null && !document.querySelector(when)) return null;
  return {
    arriving: document.querySelectorAll(".landing.is-arriving").length,
    fading: document.querySelectorAll(".landing.is-arriving-fade").length,
    landings: document.querySelectorAll(".landing").length,
    threads: document.querySelectorAll(".thread").length,
    stage: document.documentElement.dataset.ltReturn ?? null,
    timing: document.documentElement.style.getPropertyValue("--lt-d"),
  };
}
/** Throws instead of asserting: `snapshotReturn(null)` always reads. */
function present<T>(v: T | null): T {
  if (v === null) throw new Error("no return state");
  return v;
}

/** State read once, not auto-retried: the return is transient. */
const returnState = async (page: Page) => present(await page.evaluate(snapshotReturn, null));

/** State read in the first frame `selector` matches. Waiting for the
 *  element and then reading in a second round trip raced the 180ms
 *  reduced-motion fade on CI: the class was seen, and by the read the return
 *  had finished (`stage: null`). */
async function returnStateWhen(page: Page, selector: string) {
  const handle = await page.waitForFunction(snapshotReturn, selector, {
    polling: "raf",
    timeout: 2000,
  });
  return present(await handle.jsonValue());
}

test("Escape in a settled chat returns to an empty landing", async ({ page }) => {
  await settledChat(page);
  await page.keyboard.press("Escape");

  const mid = await returnStateWhen(page, ".landing.is-arriving");
  expect(mid).toMatchObject({ arriving: 1, threads: 1, stage: "return" });

  await expect(page.locator(".thread")).toHaveCount(0, { timeout: 1500 });
  expect(await returnState(page)).toEqual({
    arriving: 0,
    fading: 0,
    landings: 1,
    threads: 0,
    stage: null,
    timing: "",
  });
  await expect(page).not.toHaveURL(/c-e2e/);
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await expect(box).toHaveValue("");
  await expect(box).toBeFocused();
  // And it is the conversation's way out, not its end: still in the sidebar.
  await expect(page.locator(".landing")).not.toHaveClass(/fade-in/);
});

test("Escape does nothing while Minerva is considering", async ({ page }) => {
  await holdChat(page);
  await askFromLanding(page);
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  await expect(page.getByText("considering")).toBeVisible();

  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
  expect(await returnState(page)).toMatchObject({ landings: 0, threads: 1, stage: null });
});

test("Escape keeps a draft: it does not leave over unsent text", async ({ page }) => {
  await settledChat(page);
  await page.getByPlaceholder("Continue the enquiry…").fill("and Kant?");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);

  expect(await returnState(page)).toMatchObject({ landings: 0, threads: 1, stage: null });
  await expect(page.getByPlaceholder("Continue the enquiry…")).toHaveValue("and Kant?");
});

test("an Escape another surface claims does not also leave", async ({ page }) => {
  await settledChat(page);
  await page.getByRole("button", { name: "Scope: All works" }).click();
  await expect(page.getByRole("listbox").or(page.getByRole("dialog")).first()).toBeVisible();

  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
  expect(await returnState(page)).toMatchObject({ landings: 0, threads: 1, stage: null });

  // The next one, with nothing open, does.
  await page.keyboard.press("Escape");
  await expect(page.locator(".thread")).toHaveCount(0, { timeout: 1500 });
});

test("from a scrolled chat the composer lands on the landing box", async ({ page }) => {
  const long = Array.from({ length: 1500 }, (_, i) => `word${i}`).join(" ");
  const sse = [
    'event: meta\ndata: {"conversation_id":"c-e2e","title":"Owl","citations":[],"abstained":false,"backend":"test"}\n\n',
    `event: delta\ndata: {"text":"${long}"}\n\n`,
    `event: done\ndata: {"response":"${long}","paragraphs":["${long}"],"dominant":"P"}\n\n`,
  ].join("");
  await page.route("**/api/chat", (route) =>
    route.fulfill({ status: 200, headers: { "content-type": "text/event-stream" }, body: sse }),
  );
  await askFromLanding(page);
  await expect(page.getByText("word1499")).toBeVisible();
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0);

  await page.evaluate(() => {
    (window as unknown as { __before: Set<Animation> }).__before = new Set(
      document.getAnimations(),
    );
  });
  await page.keyboard.press("Escape");
  // Freeze in the first frame the layer exists, inside the page: a second
  // round trip could find the 650ms flight already over on a slow runner.
  await page.waitForFunction(
    () => {
      if (!document.querySelector(".landing.is-arriving")) return false;
      const before = (window as unknown as { __before: Set<Animation> }).__before;
      for (const a of document.getAnimations()) if (!before.has(a)) a.pause();
      return true;
    },
    undefined,
    { polling: "raf", timeout: 2000 },
  );

  // The flight's last frame: the composer sits on the (hidden) landing box.
  const lastFrame = await page.evaluate(() => {
    const before = (window as unknown as { __before: Set<Animation> }).__before;
    for (const a of document.getAnimations()) {
      if (before.has(a)) continue;
      a.currentTime = 650;
    }
    const c = document.querySelector(".composer")?.getBoundingClientRect();
    const b = document.querySelector(".landing-input-wrap")?.getBoundingClientRect();
    if (!c || !b) throw new Error("no composer or no landing box");
    for (const a of document.getAnimations()) if (!before.has(a)) a.play();
    return {
      c: { top: c.top, x: c.left + c.width / 2, w: c.width, h: c.height },
      b: { top: b.top, x: b.left + b.width / 2, w: b.width, h: b.height },
    };
  });
  expect(Math.abs(lastFrame.c.top - lastFrame.b.top)).toBeLessThanOrEqual(1);
  expect(Math.abs(lastFrame.c.x - lastFrame.b.x)).toBeLessThanOrEqual(1);
  expect(Math.abs(lastFrame.c.w - lastFrame.b.w)).toBeLessThanOrEqual(1);
  // …at the box's height too, or it steps on the last frame (#854).
  expect(Math.abs(lastFrame.c.h - lastFrame.b.h)).toBeLessThanOrEqual(1);

  // …and the landing in flow puts its box exactly there: no jump on arrival.
  await expect(page.locator(".thread")).toHaveCount(0, { timeout: 1500 });
  const rest = await page.locator(".landing-input-wrap").boundingBox();
  if (!rest) throw new Error("landing box has no box");
  expect(Math.abs(rest.y - lastFrame.b.top)).toBeLessThanOrEqual(1);
  expect(Math.abs(rest.x + rest.width / 2 - lastFrame.b.x)).toBeLessThanOrEqual(1);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

test("a resize mid-return arrives at once, at the new width (#865)", async ({ page }) => {
  // The return pins its fixed landing layer in px when it starts. A width
  // change mid-flight used to leave the layer at the old width until the
  // flight ended, and the landing's furniture then jumped (170px at 1440 →
  // 1100). The return now watches the viewport as the lift does, and its cut
  // is to arrive: navigate, unstage, and let the landing lay out in flow.
  await settledChat(page);
  await page.evaluate(() => {
    (window as unknown as { __before: Set<Animation> }).__before = new Set(
      document.getAnimations(),
    );
  });
  await page.keyboard.press("Escape");
  // Freeze the flight in its first frame, so only the interrupt can end the
  // return before the LIFT_MS + GRACE_MS (850ms) timeout.
  await page.waitForFunction(
    () => {
      if (!document.querySelector(".landing.is-arriving")) return false;
      const before = (window as unknown as { __before: Set<Animation> }).__before;
      for (const a of document.getAnimations()) if (!before.has(a)) a.pause();
      return true;
    },
    undefined,
    { polling: "raf", timeout: 2000 },
  );
  const size = page.viewportSize();
  if (!size) throw new Error("no viewport");
  await page.setViewportSize({ width: size.width - 240, height: size.height });

  // Well inside the 850ms timeout: the interrupt, not the timer, ended it.
  await page.waitForFunction(
    () =>
      !document.documentElement.dataset.ltReturn &&
      document.querySelectorAll(".landing.is-arriving").length === 0,
    undefined,
    { polling: "raf", timeout: 600 },
  );
  await expect(page.locator(".thread")).toHaveCount(0);
  const box = await page.locator(".landing-input-wrap").boundingBox();
  const main = await page.locator(".main").boundingBox();
  if (!box || !main) throw new Error("no landing box or no .main");
  // Centred in the NEW .main, not the old one.
  expect(Math.abs(box.x + box.width / 2 - (main.x + main.width / 2))).toBeLessThanOrEqual(1);
});

test.describe("Escape under reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("the landing fades in and nothing travels", async ({ page }) => {
    await settledChat(page);
    // The forward crossfade has no ghost to wait out; an Escape during it
    // is ignored, so let it finish.
    await expect(page.locator(".landing")).toHaveCount(0, { timeout: 600 });
    await page.keyboard.press("Escape");
    const mid = await returnStateWhen(page, ".landing.is-arriving-fade");
    expect(mid).toMatchObject({ arriving: 0, fading: 1, stage: "fade" });

    await expect(page.locator(".thread")).toHaveCount(0, { timeout: 600 });
    await expect(page.getByPlaceholder(LANDING_PROMPT_RE)).toBeFocused();
  });
});

test("picking a conversation mid-return goes there, not to the landing", async ({ page }) => {
  const old = {
    id: "c-old",
    title: "Earlier enquiry",
    dominant: null,
    created_at: 1,
    updated_at: 1,
  };
  await page.route("**/api/conversations", (route) =>
    route.fulfill({ json: { conversations: [old] } }),
  );
  await page.route("**/api/conversations/c-old", (route) =>
    route.fulfill({
      json: {
        ...old,
        messages: [
          {
            role: "user",
            content: "An older question",
            created_at: 1,
            dominant: null,
            abstained: null,
            citations: [],
          },
        ],
      },
    }),
  );
  await settledChat(page);
  await page.keyboard.press("Escape");
  await expect(page.locator(".landing.is-arriving")).toBeAttached();
  await page.getByText("Earlier enquiry").click();

  await expect(page).toHaveURL(/c-old/);
  // Read once, straight away: left alone the return would finish by itself.
  expect(await returnState(page)).toMatchObject({ arriving: 0, landings: 0, stage: null });
  await expect(page.locator(".turn-user-inner .turn-body")).toHaveText("An older question");
  // …and stays there once the cancelled flight's time is up.
  await page.waitForTimeout(900);
  await expect(page).toHaveURL(/c-old/);
  expect(await page.locator(".composer-wrap").getAttribute("inert")).toBeNull();
});

// ---------- Frame-level polish (#854) ----------
// Each of these freezes the flight: every animation started by Enter is
// paused in the first frame the ghost exists, then seeked. Exact frames, not
// timed samples, so a slow runner cannot move the numbers.

interface Frozen {
  __before: Set<Animation>;
}

/** Presses `key` and pauses every new animation in the first frame `when`
 *  matches (the ghost, by default) — inside the page, so no round trip can
 *  let it run on. */
async function pressFrozen(page: Page, key = "Enter", when = ".lift-ghost") {
  await page.evaluate(() => {
    (window as unknown as Frozen).__before = new Set(document.getAnimations());
  });
  await page.keyboard.press(key);
  await page.waitForFunction(
    (when) => {
      if (!document.querySelector(when)) return false;
      const before = (window as unknown as Frozen).__before;
      for (const a of document.getAnimations()) if (!before.has(a)) a.pause();
      return true;
    },
    when,
    { polling: "raf", timeout: 2000 },
  );
}

/** Seeks every animation the press started to `t` ms. */
const seekTo = (page: Page, t: number) =>
  page.evaluate((t) => {
    const before = (window as unknown as Frozen).__before;
    for (const a of document.getAnimations()) {
      if (before.has(a)) continue;
      a.pause();
      a.currentTime = t;
    }
  }, t);

/** The element's rect, read in the page (no actionability waits). */
async function boxOf(page: Page, selector: string) {
  const b = await page.evaluate((s) => {
    const r = document.querySelector(s)?.getBoundingClientRect();
    return r ? { x: r.left, y: r.top, width: r.width, height: r.height } : null;
  }, selector);
  if (!b) throw new Error(`${selector} has no box`);
  return b;
}

async function fillLanding(page: Page, text: string) {
  await page.goto("/");
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill(text);
  await box.focus();
  await landingSettled(page);
}

/** The landing's own 480ms on-load fade-in drifts it a few px; a rect read
 *  before it ends is not where the landing rests. */
const landingSettled = (page: Page) =>
  page.waitForFunction(() =>
    document
      .querySelector(".landing")
      ?.getAnimations()
      .every((a) => a.playState === "finished"),
  );

const lines = (n: number) =>
  Array.from({ length: n }, (_, i) => `Line ${i + 1} of a question.`).join("\n");

test("the turn's label has finished fading in when the flight lands", async ({ page }) => {
  await holdChat(page);
  await fillLanding(page, QUESTION);
  await pressFrozen(page);
  // The last frame before the phase drops and the label's own style takes over.
  await seekTo(page, 649);
  const opacity = await page
    .locator(".thread .turn-user .turn-meta")
    .evaluate((m) => Number(getComputedStyle(m).opacity));
  expect(opacity).toBeGreaterThan(0.99);
});

for (const n of [1, 20]) {
  test(`the composer box starts at the landing box's height (${n} lines)`, async ({ page }) => {
    await holdChat(page);
    await fillLanding(page, lines(n));
    const landing = await boxOf(page, ".landing-input-wrap");
    await pressFrozen(page);
    await seekTo(page, 0);
    const first = await boxOf(page, ".composer");
    expect(Math.abs(first.y - landing.y)).toBeLessThanOrEqual(1);
    expect(Math.abs(first.height - landing.height)).toBeLessThanOrEqual(1);
  });
}

test("the leaving landing keeps its height, so nothing on it jumps", async ({ page }) => {
  // Twenty lines make the landing taller than the 900px viewport, and the
  // chat it is swapped for is not.
  await holdChat(page);
  await fillLanding(page, lines(20));
  const before = await boxOf(page, ".landing-stats");
  await pressFrozen(page);
  await seekTo(page, 0);
  const first = await boxOf(page, ".landing-stats");
  expect(Math.abs(first.y - before.y)).toBeLessThanOrEqual(1);
});

/** The flight's transient state, read once. */
const flightState = (page: Page) =>
  page.evaluate(() => ({
    ghosts: document.querySelectorAll(".lift-ghost").length,
    leaving: document.querySelectorAll(".landing.is-leaving").length,
    timing: document.documentElement.style.getPropertyValue("--lt-d"),
  }));

test("resizing the window mid-flight cuts to the landed chat", async ({ page }) => {
  await holdChat(page);
  await fillLanding(page, QUESTION);
  await pressFrozen(page);
  await seekTo(page, 200);
  await page.setViewportSize({ width: 1100, height: 900 });
  await page.waitForFunction(() => !document.querySelector(".lift-ghost"), undefined, {
    polling: "raf",
    timeout: 500,
  });
  expect(await flightState(page)).toEqual({ ghosts: 0, leaving: 0, timing: "" });
  await expectTurnAlignedWithComposer(page);
});

test("a height-only resize (a phone keyboard) does not cut the flight", async ({ page }) => {
  await holdChat(page);
  await fillLanding(page, QUESTION);
  await pressFrozen(page);
  await seekTo(page, 200);
  await page.setViewportSize({ width: 1440, height: 700 });
  await page.evaluate(() => new Promise(requestAnimationFrame));
  expect(await flightState(page)).toMatchObject({ ghosts: 1, leaving: 1 });
});

test("toggling the theme mid-flight cuts to the landed chat", async ({ page }) => {
  await holdChat(page);
  await fillLanding(page, QUESTION);
  await pressFrozen(page);
  await seekTo(page, 400);
  await page
    .locator(".topbar")
    .getByRole("button", { name: /^Switch to/ })
    .evaluate((b) => {
      (b as HTMLButtonElement).click();
    });
  expect(await flightState(page)).toEqual({ ghosts: 0, leaving: 0, timing: "" });
});

/** A landing arrived at from a work carries its scope (#350): open the
 *  Reader on the fixture index's first work and Escape out of it. */
async function scopedLanding(page: Page, request: APIRequestContext) {
  const res = await request.get("/api/works");
  const works = (await res.json()) as { works: { work: string; lang: string }[] };
  const first = works.works[0];
  if (!first) throw new Error("/api/works returned no works — the fixture index is empty.");
  await page.goto(`/#/r/${encodeURIComponent(first.work)}?lang=${encodeURIComponent(first.lang)}`);
  await page.locator("[data-chunk-id]").first().waitFor();
  await page.keyboard.press("Escape");
  await expect(page.locator(".landing .chat-scope__work")).toBeVisible();
}

test("the scope pill rides inside the box", async ({ page, request }) => {
  await holdChat(page);
  await scopedLanding(page, request);
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill(QUESTION);
  await box.focus();
  await landingSettled(page);

  await pressFrozen(page);
  await seekTo(page, 325);
  const composer = await boxOf(page, ".composer");
  const pill = await boxOf(page, ".composer .chat-scope-control");
  expect(pill.x).toBeGreaterThanOrEqual(composer.x);
  expect(pill.y).toBeGreaterThanOrEqual(composer.y);
  expect(pill.x + pill.width).toBeLessThanOrEqual(composer.x + composer.width);
  expect(pill.y + pill.height).toBeLessThanOrEqual(composer.y + composer.height);
  // Its own opacity and every ancestor's: a fading footer would hide it too.
  const opacity = await page.evaluate(() => {
    let o = 1;
    for (let el = document.querySelector(".composer .chat-scope-control"); el;) {
      o *= Number(getComputedStyle(el).opacity);
      el = el.parentElement;
    }
    return o;
  });
  expect(opacity).toBe(1);
});

/** Runs in the page: each composer's pill by accessible name — the chat's
 *  (`.composer`) and the landing's — "absent" for one not mounted. With
 *  `when`, null until that selector matches. */
function pillNames(when: string | null) {
  if (when !== null && !document.querySelector(when)) return null;
  const name = (sel: string) => document.querySelector(sel)?.getAttribute("aria-label") ?? "absent";
  return {
    chat: name(".composer .chat-scope__pill"),
    landing: name(".landing .chat-scope__pill"),
  };
}

test("a scoped chat returns to an 'All works' landing without a flip", async ({
  page,
  request,
}) => {
  await answerChatAtOnce(page);
  await scopedLanding(page, request);
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill(QUESTION);
  await box.press("Enter");
  await expect(page.getByText("Dusk falls.")).toBeVisible();
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
  await expect(page.locator(".composer .chat-scope__work")).toBeVisible();

  await page.keyboard.press("Escape");
  // Read once, in the return's first frame — never auto-retried, which would
  // wait out a scoped pill until it cleared itself. The chat composer's pill
  // is the one the user sees travel: the landing box is hidden throughout.
  const first = await page.waitForFunction(pillNames, ".landing.is-arriving", {
    polling: "raf",
    timeout: 2000,
  });
  expect(await first.jsonValue()).toEqual({
    chat: "Scope: All works",
    landing: "Scope: All works",
  });

  await expect(page.locator(".thread")).toHaveCount(0, { timeout: 1500 });
  expect(await page.evaluate(pillNames, null)).toEqual({
    chat: "absent",
    landing: "Scope: All works",
  });
});

// ---------- Frame 0 is the landing card, ring included (#864), and phones (#870) ----------

/** The card's rect and its focus ring, read in the page. The ring is the
 *  card's `:focus-within` border and halo; the textarea draws none. */
const cardLook = (page: Page, selector: string) =>
  page.evaluate((s) => {
    const el = document.querySelector(s);
    if (!el) throw new Error(`${s} is not mounted`);
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return {
      box: { x: r.left, y: r.top, width: r.width, height: r.height },
      ring: { border: cs.borderTopColor, shadow: cs.boxShadow },
    };
  }, selector);

function expectSameBox(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
) {
  expect(Math.abs(a.x - b.x)).toBeLessThanOrEqual(1);
  expect(Math.abs(a.y - b.y)).toBeLessThanOrEqual(1);
  expect(Math.abs(a.width - b.width)).toBeLessThanOrEqual(1);
  expect(Math.abs(a.height - b.height)).toBeLessThanOrEqual(1);
}

for (const [label, viewport] of [
  ["desktop", { width: 1440, height: 900 }],
  ["phone", { width: 390, height: 844 }],
] as const) {
  test(`frame 0 is the focused landing card, ring and all, on ${label} (#864)`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await holdChat(page);
    await fillLanding(page, QUESTION);
    const landing = await cardLook(page, ".landing-input-wrap");
    await pressFrozen(page);
    await seekTo(page, 0);
    const first = await cardLook(page, ".composer");
    expectSameBox(first.box, landing.box);
    // The chat card is focused from mount; its ring must not fade in from
    // nothing while the landing's, hidden with its box, has already gone.
    expect(first.ring).toEqual(landing.ring);
  });
}

test.describe("on a phone (#870)", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("the flight lands on a chat card the landing card's shape", async ({ page }) => {
    await holdChat(page);
    await fillLanding(page, QUESTION);
    const landing = await boxOf(page, ".landing-input-wrap");
    await page.keyboard.press("Enter");
    await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
    const chat = await boxOf(page, ".composer");
    // Same 12px gutters, so the same width and centre; the chat card is
    // shorter (one row, not three) and pinned to the bottom.
    expect(Math.abs(chat.x - landing.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(chat.width - landing.width)).toBeLessThanOrEqual(1);
    expect(chat.height).toBeLessThan(landing.height);
    // The question lands in the thread, and the chat input is ready.
    await expect(page.locator(".turn-user .turn-body")).toHaveText(QUESTION);
    await expect(page.locator(".composer-input")).toBeFocused();
  });

  test("Escape returns the chat card onto the landing card", async ({ page }) => {
    await settledChat(page);
    await pressFrozen(page, "Escape", ".landing.is-arriving");
    await seekTo(page, 649);
    const composer = await boxOf(page, ".composer");
    const target = await boxOf(page, ".landing-input-wrap");
    expectSameBox(composer, target);
    await page.evaluate(() => {
      for (const a of document.getAnimations()) a.play();
    });
    await expect(page.locator(".thread")).toHaveCount(0, { timeout: 1500 });
    expectSameBox(await boxOf(page, ".landing-input-wrap"), target);
  });
});
