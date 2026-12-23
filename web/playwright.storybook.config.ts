import { defineConfig, devices } from "@playwright/test";

// Storybook render gate (#928). A separate config from playwright.config.ts
// because it needs no backend: it builds Storybook, serves the static
// output, and opens every story. Building alone is not enough — on
// 2026-12-19 the build passed while 12 of 114 stories threw on render.

const PORT = 6107;

export default defineConfig({
  testDir: "./tests/storybook",
  // Not the default test-results/, which the browser suite uses: Playwright
  // empties its output folder at the start of a run, so two suites running at
  // once deleted each other's traces (#1048).
  outputDir: "./test-results-storybook",
  fullyParallel: false,
  workers: 1,
  retries: 0, // as playwright.config.ts: a flaky gate is a defective gate
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [["github"], ["list"]] : [["list"]],
  use: { baseURL: `http://127.0.0.1:${PORT}` },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command:
      `STORYBOOK_DISABLE_TELEMETRY=1 storybook build --quiet -o storybook-static && ` +
      `vite preview --outDir storybook-static --host 127.0.0.1 --port ${PORT} --strictPort`,
    url: `http://127.0.0.1:${PORT}/index.json`,
    // Always a fresh build: reusing a server would test whatever stale
    // build happened to be listening.
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
