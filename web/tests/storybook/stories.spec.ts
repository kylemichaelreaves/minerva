import { test, expect } from "@playwright/test";

// Every story renders (#928).
//
// A thrown render does NOT look like an error to the page. Measured on
// storybook-solidjs-vite 11.0.1: the renderer catches it, logs "Error
// rendering story '<id>'" through console.error, writes the message into
// `#error-message`, and still sets `sb-show-main` on the body, so neither
// `pageerror` nor the `sb-show-errordisplay` class fires. This spec's first
// draft waited on those two and passed with 12 stories dead. So: wait for the
// preparing state to end, then read `#error-message` and the console.
//
// No story may depend on a backend. Some stories fetch `/api/...`, and
// `vite preview` proxies that to localhost:8000: locally a running
// `minerva serve` answered and the spec passed, while CI had none, got 502s,
// and failed 15 stories that had rendered fine. So every `/api` request is
// answered here with a 503, the same on every machine, and the browser's own
// "Failed to load resource" log line is not a render error. A story that
// cannot survive a failed fetch still fails, through `#error-message`.

interface IndexEntry {
  id: string;
  type: "story" | "docs";
}

test("every story renders without an error", async ({ page, request }) => {
  const index = (await (await request.get("/index.json")).json()) as {
    entries: Record<string, IndexEntry>;
  };
  const ids = Object.values(index.entries)
    .filter((e) => e.type === "story")
    .map((e) => e.id);
  // A build that found no stories would pass the loop below vacuously.
  expect(ids.length).toBeGreaterThan(100);

  await page.route("**/api/**", (route) => route.fulfill({ status: 503, body: "" }));

  const broken: string[] = [];
  let errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource"))
      errors.push(m.text());
  });

  for (const id of ids) {
    errors = [];
    await page.goto(`/iframe.html?id=${id}&viewMode=story`);
    await page.waitForFunction(() => {
      const c = document.body.classList;
      return (
        !c.contains("sb-show-preparing-story") &&
        (c.contains("sb-show-main") || c.contains("sb-show-errordisplay"))
      );
    });
    const message = await page.evaluate(
      () => document.querySelector("#error-message")?.textContent.trim() ?? "",
    );
    const problem = message || errors[0];
    if (problem) broken.push(`${id}: ${problem.split("\n")[0]?.slice(0, 160) ?? ""}`);
  }
  expect(broken).toEqual([]);
});

// #993: answering `/api` with a 503 above makes the render gate the same on
// every machine, but not the stories: opened in `storybook dev`, a story that
// fetches shows whatever the developer's local `minerva serve` returns, or its
// failed-fetch state when none is running. Every story must render from data
// it was handed. Any `/api` request a story issues is a failure here.
test("no story fetches the backend", async ({ page, request }) => {
  const index = (await (await request.get("/index.json")).json()) as {
    entries: Record<string, IndexEntry>;
  };
  const ids = Object.values(index.entries)
    .filter((e) => e.type === "story")
    .map((e) => e.id);
  expect(ids.length).toBeGreaterThan(100);

  let hits: string[] = [];
  await page.route("**/api/**", (route) => {
    hits.push(new URL(route.request().url()).pathname);
    return route.fulfill({ status: 503, body: "" });
  });

  const fetching: string[] = [];
  for (const id of ids) {
    hits = [];
    await page.goto(`/iframe.html?id=${id}&viewMode=story`);
    await page.waitForFunction(() => {
      const c = document.body.classList;
      return (
        !c.contains("sb-show-preparing-story") &&
        (c.contains("sb-show-main") || c.contains("sb-show-errordisplay"))
      );
    });
    if (hits.length) fetching.push(`${id}: ${[...new Set(hits)].join(", ")}`);
  }
  expect(fetching).toEqual([]);
});

// #945: Storybook 9 moved viewports to the globals API. Under the pre-9
// `parameters.viewport.viewports` / `defaultViewport` keys every story's
// frame stayed at the manager's full width (1100px here), so the "mobile"
// stories never rendered at a phone width. Measured in the manager UI,
// which is what applies a viewport global to the preview iframe.
test("mobile stories open at their phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 1000 });
  const frameWidth = async (id: string) => {
    await page.goto(`/?path=/story/${id}`);
    const frame = page.locator("#storybook-preview-iframe");
    await expect(frame).toBeVisible();
    await expect
      .poll(async () => frame.frameLocator(":scope").locator("body.sb-show-main").count())
      .toBe(1);
    return Math.round((await frame.boundingBox())?.width ?? 0);
  };
  expect(await frameWidth("chat-landing--mobile")).toBe(390);
  expect(await frameWidth("chat-landing--mobile-narrow")).toBe(375);
  expect(await frameWidth("shell-mobiletopbar--title-only")).toBe(390);
  expect(await frameWidth("chat-landing--default")).toBeGreaterThan(768);
});
