import type { Page } from "@playwright/test";
import { test, expect } from "./fixtures";
import { LANDING_PROMPT_RE } from "../../src/components/cards/landingPrompts";

// The landing card and the chat card are one component in two sizes: they
// share radius, background and border, and differ only in resting height.

const QUESTION = "What does Hegel mean by the owl of Minerva?";

test.use({ viewport: { width: 1280, height: 800 } });

async function holdChat(page: Page) {
  await page.route("**/api/chat", () => {
    // Never fulfilled, on purpose: the thread stays in "thinking".
  });
}

/** Resolves once the element's running transitions have ended. */
async function transitionsEnded(page: Page, selector: string) {
  await page.locator(selector).evaluate(async (el) => {
    await Promise.allSettled(el.getAnimations().map((a) => a.finished));
  });
}

/** Read at rest: the focus ring recolours the border (and transitions), so
 *  blur first and wait out the transition. */
async function cardLook(page: Page, selector: string) {
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  await transitionsEnded(page, selector);
  return page.locator(selector).evaluate((el) => {
    const cs = getComputedStyle(el);
    return {
      radius: cs.borderTopLeftRadius,
      background: cs.backgroundColor,
      border: cs.borderTopColor,
    };
  });
}

/** One mechanism, the app's own: the theme it restores on load. Setting
 *  `data-theme` directly was overwritten by the app's theme init, which is
 *  why a second `page.evaluate` used to follow every navigation (#871). */
async function setTheme(page: Page, theme: "light" | "dark") {
  await page.addInitScript((t) => {
    localStorage.setItem("minerva:theme", t);
  }, theme);
}

for (const theme of ["light", "dark"] as const) {
  test.describe(`${theme} theme`, () => {
    test.beforeEach(async ({ page }) => {
      await setTheme(page, theme);
      await holdChat(page);
      await page.goto("/");
    });

    async function beginQuestion(page: Page) {
      const box = page.getByPlaceholder(LANDING_PROMPT_RE);
      await box.fill(QUESTION);
      await box.press("Enter");
      await expect(page.getByPlaceholder("Continue the enquiry…")).toBeVisible();
      await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 3000 });
    }

    test("landing and chat cards share radius, background and border", async ({ page }) => {
      const landing = await cardLook(page, ".landing-input-wrap");
      await beginQuestion(page);
      const chat = await cardLook(page, ".composer");
      expect(chat).toEqual(landing);
      expect(landing.radius).toBe("10px");
    });

    test("send is a filled accent pill", async ({ page }) => {
      const accent = await page.evaluate(() => {
        const probe = document.createElement("i");
        probe.style.backgroundColor = "var(--accent)";
        document.body.append(probe);
        const c = getComputedStyle(probe).backgroundColor;
        probe.remove();
        return c;
      });
      const send = page.locator(".compose-send");
      await page.getByPlaceholder(LANDING_PROMPT_RE).fill("x");
      await expect(send).toHaveCSS("background-color", accent);
      expect((await send.boundingBox())?.height).toBeCloseTo(30, 1);
    });

    test("an empty card's send is disabled and greyed, not accent (#871)", async ({ page }) => {
      const tokens = await page.evaluate(() => {
        const probe = document.createElement("i");
        probe.style.backgroundColor = "var(--rule)";
        probe.style.color = "var(--ink-mute)";
        document.body.append(probe);
        const cs = getComputedStyle(probe);
        const out = { background: cs.backgroundColor, color: cs.color };
        probe.remove();
        return out;
      });
      // Empty is the `.disabled` class; the attribute is for awaiting a reply.
      const send = page.locator(".compose-send");
      await expect(page.getByPlaceholder(LANDING_PROMPT_RE)).toHaveValue("");
      await expect(send).toHaveClass(/\bdisabled\b/);
      await expect(send).toHaveCSS("background-color", tokens.background);
      await expect(send).toHaveCSS("color", tokens.color);
    });

    test("rests at three lines on the landing and two in the chat", async ({ page }) => {
      const landingH = await page.locator(".landing-input").evaluate((el) => el.clientHeight);
      expect(landingH).toBeGreaterThanOrEqual(104);
      await beginQuestion(page);
      const chatH = await page.locator(".composer-input").evaluate((el) => el.clientHeight);
      expect(chatH).toBeGreaterThanOrEqual(64);
    });
  });
}

// Parity alone would pass with both cards wrong the same way: pin the dark
// card's own values, which were contrast-measured for it (#871).
test("dark: the card is --paper-raised #1b1713 with a hairline-only shadow", async ({ page }) => {
  await setTheme(page, "dark");
  await page.goto("/");
  // `.compose-card` transitions `box-shadow`, and the focus ring is a
  // box-shadow layer. A single read straight after the blur raced it: CI run
  // 50561700018 received `…, rgba(201, 122, 101, 0.004) 0px 0px 0px
  // 0.0733092px`, a ring 2% present. Whether that was the tail of the fade-out
  // or a late `autofocus` fading in was not established (locally, autofocus
  // had landed before the blur in 15 of 15 runs). This handles both: wait
  // for the focus, blur, then poll until the transition settles.
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await expect(box).toBeFocused();
  await box.blur();
  const card = page.locator(".landing-input-wrap");
  await expect(card).toHaveCSS("background-color", "rgb(27, 23, 19)");
  // One layer, `0 1px 0`: no blurred drop shadow on a dark page.
  await expect
    .poll(() => card.evaluate((el) => getComputedStyle(el).boxShadow))
    .toMatch(/^rgb\([^)]*\) 0px 1px 0px 0px$/);
});

// One focus indication: the card's ring. The global `:focus-visible` rule
// would otherwise paint a square accent outline over the card's rounded border.

async function focusRingOf(page: Page, placeholder: string | RegExp, card: string) {
  const box = page.getByPlaceholder(placeholder);
  // Keyboard modality, so `:focus-visible` applies as it does for real users.
  for (let i = 0; i < 40; i++) {
    if (await box.evaluate((el) => el === document.activeElement)) break;
    await page.keyboard.press("Tab");
  }
  await expect(box).toBeFocused();
  await transitionsEnded(page, card);
  const input = await box.evaluate((el) => getComputedStyle(el).outlineStyle);
  const ring = await page.locator(card).evaluate((el) => {
    const cs = getComputedStyle(el);
    const probe = document.createElement("i");
    probe.style.color = "var(--ink)";
    document.body.append(probe);
    const ink = getComputedStyle(probe).color;
    probe.remove();
    return { border: cs.borderTopColor, ink, shadow: cs.boxShadow };
  });
  return { input, ring };
}

test.describe("focus ring", () => {
  for (const theme of ["light", "dark"] as const) {
    test(`landing: only the card shows the ring (${theme})`, async ({ page }) => {
      await setTheme(page, theme);
      await holdChat(page);
      await page.goto("/");
      const { input, ring } = await focusRingOf(page, LANDING_PROMPT_RE, ".landing-input-wrap");
      expect(input).toBe("none");
      expect(ring.border).toBe(ring.ink);
    });

    test(`chat: only the card shows the ring (${theme})`, async ({ page }) => {
      await setTheme(page, theme);
      await holdChat(page);
      await page.goto("/");
      const box = page.getByPlaceholder(LANDING_PROMPT_RE);
      await box.fill(QUESTION);
      await box.press("Enter");
      await expect(page.getByPlaceholder("Continue the enquiry…")).toBeVisible();
      await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 3000 });
      const { input, ring } = await focusRingOf(page, "Continue the enquiry…", ".composer");
      expect(input).toBe("none");
      expect(ring.border).toBe(ring.ink);
    });
  }
});

// Between the phone breakpoint and ~1064px the 280px sidebar and the
// landing's padding leave less than 720px: the card must shrink to fit.
test.describe("on a narrow desktop", () => {
  test.use({ viewport: { width: 1024, height: 768 } });

  test("the landing card stays inside the landing's column with the sidebar open", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.locator(".sidebar")).toBeVisible();
    const card = await page.locator(".landing-input-wrap").boundingBox();
    // The landing's content box: a centred card too wide for it bleeds into
    // its 32px padding on both sides before it passes the border box.
    const landing = await page.locator(".landing").evaluate((el) => {
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return {
        left: r.left + parseFloat(cs.paddingLeft),
        right: r.right - parseFloat(cs.paddingRight),
      };
    });
    if (!card) throw new Error("card has no box");
    expect(card.x).toBeGreaterThanOrEqual(landing.left);
    expect(card.x + card.width).toBeLessThanOrEqual(landing.right);
  });

  test("nothing on the landing pushes the page sideways beside the sidebar", async ({ page }) => {
    // `vw` measures the viewport, not `.main`: the landing's old mode row was
    // `min(960px, 92vw)` and scrolled the page 241px sideways here, despite
    // `html { overflow-x: clip }` (#869, gone with the row in #875).
    await page.goto("/");
    await expect(page.locator(".sidebar")).toBeVisible();
    await expect(page.getByPlaceholder(LANDING_PROMPT_RE)).toBeVisible();
    const sideways = await page.evaluate(() => {
      const d = document.documentElement;
      window.scrollTo(500, 0);
      return { overflow: d.scrollWidth - d.clientWidth, scrollX: window.scrollX };
    });
    expect(sideways.scrollX).toBe(0);
    expect(sideways.overflow).toBeLessThanOrEqual(0);
  });
});

// ---- Phones ---------------------------------------------------------------
// The card is the same card at 390px, with 12px gutters; send shrinks to a
// 44px arrow-only circle (named by its label), and a long work title
// truncates inside the pill instead of pushing send out of the card.

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  async function phoneChat(page: Page) {
    await holdChat(page);
    await page.goto("/");
    const box = page.getByPlaceholder(LANDING_PROMPT_RE);
    await box.fill(QUESTION);
    await box.press("Enter");
    await expect(page.getByPlaceholder("Reply to Minerva…")).toBeVisible();
    await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 3000 });
  }

  /** Scope the open chat to the fixture's longest-titled work, via the picker. */
  async function scopeToLongestTitle(page: Page): Promise<string> {
    const res = await page.request.get("/api/works");
    const { works } = (await res.json()) as { works: { display_title: string }[] };
    const longest = works.map((w) => w.display_title).sort((a, b) => b.length - a.length)[0];
    if (!longest) throw new Error("/api/works returned no works");
    await page.getByRole("button", { name: "Scope: All works" }).click();
    await page.getByPlaceholder("Filter works by title or author…").fill(longest);
    await page.locator(".chat-scope-pop__row").first().click();
    return longest;
  }

  test("phone: the card keeps its border and radius", async ({ page }) => {
    await holdChat(page);
    await page.goto("/");
    const look = await cardLook(page, ".landing-input-wrap");
    expect(look.radius).toBe("10px");
    expect(look.border).not.toBe("rgba(0, 0, 0, 0)");
    await phoneChat(page);
    const chat = await cardLook(page, ".composer");
    expect(chat).toEqual(look);
  });

  // 12px from both edges at every phone width. The landing's own gutter is
  // 12px at ≤390 and 16px above it, where the card bleeds 4px into it
  // (`--card-bleed`) — the range 390 and 320 alone never measured (#871).
  // `toBeCloseTo`: box edges are fractional under non-integer scaling.
  for (const width of [320, 390, 600]) {
    test(`phone: the landing card sits 12px from both edges at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await holdChat(page);
      await page.goto("/");
      const box = await page.locator(".landing-input-wrap").boundingBox();
      // `html` reserves a scrollbar gutter, so the right edge is measured
      // against the landing's own box, not the viewport.
      const landing = await page.locator(".landing").boundingBox();
      if (!box || !landing) throw new Error("card or landing has no box");
      expect(box.x).toBeCloseTo(landing.x + 12, 1);
      expect(box.x + box.width).toBeCloseTo(landing.x + landing.width - 12, 1);
    });
  }

  test("phone: send is a 44px circle named by its label", async ({ page }) => {
    await phoneChat(page);
    const send = page.getByRole("button", { name: "Send" });
    const box = await send.boundingBox();
    expect(box?.width).toBeCloseTo(44, 1);
    expect(box?.height).toBeCloseTo(44, 1);
  });

  test("phone: a long work title truncates and send stays inside the card", async ({ page }) => {
    await phoneChat(page);
    const title = await scopeToLongestTitle(page);
    const work = page.locator(".composer .chat-scope__work");
    await expect(work).toHaveText(title);
    expect(await work.evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);

    const card = await page.locator(".composer").boundingBox();
    const send = await page.locator(".composer .compose-send").boundingBox();
    if (!card || !send) throw new Error("card or send has no box");
    expect(send.x).toBeGreaterThanOrEqual(card.x);
    expect(send.x + send.width).toBeLessThanOrEqual(card.x + card.width);
  });

  // "On screen" alone cannot see the phone rules: the desktop picker's
  // `max-width: 90vw`, anchored at the pill, also stays on screen (measured:
  // right edge 386 of 390, 318 of 320, 278 of 280), and only overhangs the
  // card. Inside the card is what the re-anchoring buys, so assert that too.
  for (const width of [390, 320]) {
    test(`phone: the scope picker fits on screen and inside the card at ${width}px`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: width === 320 ? 700 : 844 });
      await phoneChat(page);
      await page.getByRole("button", { name: "Scope: All works" }).click();
      const pop = await page.locator(".chat-scope-pop").boundingBox();
      const card = await page.locator(".composer").boundingBox();
      if (!pop || !card) throw new Error("picker or card has no box");
      expect(pop.x).toBeGreaterThanOrEqual(0);
      expect(pop.x + pop.width).toBeLessThanOrEqual(width);
      expect(pop.x).toBeGreaterThanOrEqual(card.x);
      expect(pop.x + pop.width).toBeLessThanOrEqual(card.x + card.width);
    });
  }
  // The landing footer used to carry a hint ("ask about a passage, a work, an
  // author") that needed 240px and got at most 212 at any phone width, so it
  // never read in full; the placeholder already asks the question (#874).
  for (const width of [390, 320]) {
    test(`phone: no text in the landing card's footer is cut off at ${width}px`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 844 });
      await holdChat(page);
      await page.goto("/");
      await expect(page.locator(".landing-input-foot")).toBeVisible();
      const clipped = await page.locator(".landing-input-foot").evaluate((foot) =>
        [...foot.querySelectorAll<HTMLElement>("*")]
          .filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim()))
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .filter((el) => !el.closest(".chat-scope__work")) // a long title truncates by design
          .filter((el) => getComputedStyle(el).clipPath !== "inset(50%)") // visually hidden: send's label
          .map((el) => el.textContent),
      );
      expect(clipped).toEqual([]);
    });
  }
});
