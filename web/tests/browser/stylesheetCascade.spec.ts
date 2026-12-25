import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { Page } from "@playwright/test";
import { test, expect } from "./fixtures";

// Rules whose outcome depends on the cascade or a media query, which the unit
// suite cannot compute. Each test loads one real stylesheet over a few lines of
// markup, so it needs no surface that would have to fetch data to appear.

const read = (path: string) =>
  readFileSync(fileURLToPath(new URL(`../../src/${path}`, import.meta.url)), "utf8");

// The styles go in with the markup, not after it: added later, they would
// start each rule's transitions and the test would read a value mid-way.
// `styles.css` supplies the shared tokens, as it does in the app.
async function load(page: Page, stylesheet: string, body: string): Promise<void> {
  const css = read("styles/styles.css") + read(stylesheet);
  await page.setContent(`<style>${css}</style>${body}`);
}

const styleOf = (page: Page, id: string, property: string) =>
  page.locator(`#${id}`).evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), property);

// The reset that strips the browser's button styling sat after the state rules
// and at the same specificity, so its `background: none` won.
test("a syntax token keeps its background when selected, governed or hovered", async ({ page }) => {
  await load(
    page,
    "Syntax/syntax.css",
    `<div class="syn">
       <button id="plain" class="syn-tok"></button>
       <button id="selected" class="syn-tok syn-focus"></button>
       <button id="governed" class="syn-tok syn-sub"></button>
       <button id="hovered" class="syn-tok syn-head-of"></button>
     </div>`,
  );
  const plain = await styleOf(page, "plain", "background-color");
  expect(plain).toBe("rgba(0, 0, 0, 0)");
  for (const id of ["selected", "governed", "hovered"]) {
    expect(await styleOf(page, id, "background-color"), id).not.toBe(plain);
  }
});

const MOVING = `
  <div class="thinking"><span class="dots"><span id="dot"></span></span></div>
  <div class="thread-skeleton"><div id="skeleton" class="skeleton-turn"></div></div>
  <div id="turn" class="fade-in"></div>`;

test("the chat's own animations run by default", async ({ page }) => {
  await load(page, "features/Landing/landing.css", MOVING);
  for (const id of ["dot", "skeleton", "turn"]) {
    expect(await styleOf(page, id, "animation-name"), id).not.toBe("none");
  }
});

test("the chat's own animations stop under reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await load(page, "features/Landing/landing.css", MOVING);
  for (const id of ["dot", "skeleton", "turn"]) {
    expect(await styleOf(page, id, "animation-name"), id).toBe("none");
  }
  // `fadeIn` starts at opacity 0, so stopping it must leave the turn visible.
  expect(await styleOf(page, "turn", "opacity")).toBe("1");
});
