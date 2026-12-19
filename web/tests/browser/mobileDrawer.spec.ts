import { test, expect } from "./fixtures";

// #898: styles.css carried a legacy `≤760px` block that styled `.sidebar`
// beside mobile.css's `≤768px` drawer. Its `.sidebar.collapsed { opacity: 0 }`
// was never reset by mobile.css, so a sidebar collapsed on desktop and then
// opened as the phone drawer rendered invisible while still taking taps.

test("a sidebar collapsed on desktop opens as a visible drawer on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/#/metrics");
  await page.getByRole("button", { name: "Collapse sidebar" }).click();
  await expect(page.locator(".sidebar")).toHaveClass(/collapsed/);

  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByRole("button", { name: "Open menu" }).click();
  await expect(page.locator("body")).toHaveAttribute("data-mobile-drawer", "open");

  const sidebar = page.locator(".sidebar");
  // Wait out the slide-in so the read is at rest.
  await expect
    .poll(() => sidebar.evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).m41))
    .toBe(0);
  const look = await sidebar.evaluate((el) => {
    const cs = getComputedStyle(el);
    return { opacity: cs.opacity, pointerEvents: cs.pointerEvents };
  });
  expect(look).toEqual({ opacity: "1", pointerEvents: "auto" });

  // Visible is not enough: the desktop's collapsed rail hides the brand,
  // history and footer, and mobile.css only reset its width. On a phone the
  // drawer is always the full sidebar.
  await expect(sidebar).not.toHaveClass(/collapsed/);
  await expect(sidebar.getByText("New conversation")).toBeVisible();

  // And the desktop choice survives the round trip.
  await page.getByRole("button", { name: "Close menu" }).click();
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(sidebar).toHaveClass(/collapsed/);
});

// The drawer's scrim used to be `body::after`, at z-index 55 in the root
// stacking context, while the drawer's 60 is inside `.app` (z-index 2). The
// scrim covered the drawer, so every tap on a drawer item or on the scrim
// itself landed on a pseudo-element with no handler. Real mouse clicks at
// the element's centre, never `force`, so hit-testing is what is under test.
test("on a phone the open drawer takes taps, and the scrim closes it", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/#/metrics");
  const drawer = () => page.locator("body").getAttribute("data-mobile-drawer");

  await page.getByRole("button", { name: "Open menu" }).click();
  await expect.poll(drawer).toBe("open");
  const sidebar = page.locator(".sidebar");
  await expect
    .poll(() => sidebar.evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).m41))
    .toBe(0);

  const hit = (name: string) =>
    sidebar.getByRole("button", { name }).evaluate((el) => {
      const r = el.getBoundingClientRect();
      return el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
    });
  expect(await hit("New conversation")).toBe(true);
  expect(await hit("Close menu")).toBe(true);

  // The scrim: right of the 85%-wide drawer.
  await page.mouse.click(360, 400);
  await expect.poll(drawer).toBe(null);
});

// Between 761 and 768px the legacy block did not apply, so the drawer was
// already correct there; the breakpoint is one number now (`MOBILE_MAX`).
test("the mobile layout starts at 768px and stops at 769px", async ({ page }) => {
  for (const [width, mobile] of [
    [768, true],
    [769, false],
  ] as const) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/#/metrics");
    await expect(page.getByRole("button", { name: "Open menu" })).toHaveCount(mobile ? 1 : 0);
  }
});
