import type { Page } from "@playwright/test";
import { test, expect } from "./fixtures";
import { LANDING_PROMPT_RE } from "../../src/components/cards/landingPrompts";

// #851: the document is the chat's scroller, not `.scroll` — nothing in the
// shell bounds `.scroll`'s height, so it grows to its content. Stick-to-bottom
// and the topbar's scrolled state have to follow the window, and jsdom cannot
// see any of this.

const PARAGRAPHS = Array.from(
  { length: 40 },
  (_, i) =>
    `Paragraph ${i + 1}. ` +
    "The owl of Minerva spreads its wings only with the falling of the dusk. ".repeat(4),
);

function sse(paragraphs: string[]): string {
  const text = paragraphs.join("\n\n");
  return [
    `event: meta\ndata: ${JSON.stringify({ conversation_id: "c-scroll", title: "Owl", citations: [], abstained: false, backend: "test" })}\n\n`,
    `event: delta\ndata: ${JSON.stringify({ text })}\n\n`,
    `event: done\ndata: ${JSON.stringify({ response: text, paragraphs, dominant: "P" })}\n\n`,
  ].join("");
}

async function askWithLongReply(page: Page) {
  await page.route("**/api/chat", (r) =>
    r.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream" },
      body: sse(PARAGRAPHS),
    }),
  );
  await page.goto("/");
  const box = page.getByPlaceholder(LANDING_PROMPT_RE);
  await box.fill("What does Hegel mean by the owl of Minerva?");
  await box.press("Enter");
  await page.getByText("Paragraph 40.").waitFor();
  await expect(page.locator(".lift-ghost")).toHaveCount(0, { timeout: 1500 });
}

const distanceFromBottom = (page: Page) =>
  page.evaluate(() => {
    const d = document.documentElement;
    return d.scrollHeight - window.scrollY - d.clientHeight;
  });

for (const [label, viewport] of [
  ["desktop", { width: 1440, height: 900 }],
  ["phone", { width: 390, height: 844 }],
] as const) {
  test.describe(`on ${label}`, () => {
    test.use({ viewport });

    test("the page follows a long reply to its end", async ({ page }) => {
      await askWithLongReply(page);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollHeight - document.documentElement.clientHeight,
      );
      expect(overflow).toBeGreaterThan(1000);
      await expect.poll(() => distanceFromBottom(page)).toBeLessThan(2);
    });

    test("the topbar learns the page has scrolled, and unlearns it at the top", async ({
      page,
    }) => {
      await askWithLongReply(page);
      await page.evaluate(() => window.scrollTo(0, 0));
      await expect(page.locator(".topbar.scrolled, .mobile-topbar.scrolled")).toHaveCount(0);
      await page.evaluate(() => window.scrollTo(0, 400));
      await expect(page.locator(".topbar.scrolled, .mobile-topbar.scrolled")).toHaveCount(1);
    });
  });
}

test.describe("stick-to-bottom", () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test("a reader who scrolled up is not pulled back down by the next turn", async ({ page }) => {
    await askWithLongReply(page);
    await expect(page.locator(".topbar.scrolled")).toHaveCount(1);
    await page.evaluate(() => window.scrollTo(0, 0));
    // `scroll` is dispatched asynchronously; the topbar unmarking is the same
    // handler that drops stick-to-bottom, so it shows the handler has run.
    await expect(page.locator(".topbar.scrolled")).toHaveCount(0);
    // A second turn: the thread grows (user turn + thinking), which is what
    // re-runs the autoscroll effect.
    await page.unroute("**/api/chat");
    await page.route("**/api/chat", () => {
      // Never fulfilled: the second turn stays "thinking".
    });
    const composer = page.locator(".composer-input");
    await composer.fill("And Athena?");
    await composer.press("Enter");
    await page.locator(".turn-user").nth(1).waitFor();
    await page.waitForTimeout(300);
    expect(await page.evaluate(() => window.scrollY)).toBeLessThan(5);
  });
});
