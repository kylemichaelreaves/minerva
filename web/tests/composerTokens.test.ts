import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { contrastRatio } from "./helpers/contrast";
import { must } from "./helpers/must";

const css = readFileSync("src/styles/styles.css", "utf8");
const cardCss = readFileSync("src/components/cards/composeCard.css", "utf8");

/** Body of the first top-level block opened by `selector` in `source`. A
 *  renamed selector fails here, as itself, rather than later as a "missing
 *  token" (#871). */
function block(source: string, selector: string): string {
  const start = source.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`block not found: ${selector}`);
  return source.slice(start, source.indexOf("\n}", start));
}

/** Declarations of the first top-level block opened by `selector`. */
function themeVars(selector: string): Map<string, string> {
  const body = block(css, selector);
  const vars = new Map<string, string>();
  for (const m of body.matchAll(/(--[\w-]+):\s*([^;]+);/g)) {
    vars.set(must(m[1]), must(m[2]).trim());
  }
  return vars;
}

function resolve(vars: Map<string, string>, name: string): string {
  const raw = must(vars.get(name), name);
  const ref = /^var\((--[\w-]+)\)$/.exec(raw);
  return ref ? resolve(vars, must(ref[1])) : raw;
}

describe.each([
  ["light", ":root"],
  ["dark", '[data-theme="dark"]'],
])("composer tokens (%s)", (_theme, selector) => {
  const vars = themeVars(selector);
  const pair = (fg: string, bg: string) => contrastRatio(resolve(vars, fg), resolve(vars, bg));

  it("defines the shadow token", () => {
    expect(vars.get("--composer-shadow")).toBeTruthy();
  });
  it("--on-accent is legible on --accent", () => {
    expect(pair("--on-accent", "--accent")).toBeGreaterThanOrEqual(4.5);
  });
  it("--ink is legible on --paper-raised", () => {
    expect(pair("--ink", "--paper-raised")).toBeGreaterThanOrEqual(4.5);
  });
  it("--ink-mute (key caps) is legible on --paper-raised", () => {
    expect(pair("--ink-mute", "--paper-raised")).toBeGreaterThanOrEqual(4.5);
  });
  // Whatever token the card's hint words and placeholder are drawn in, measured
  // on the card. Both were `--ink-faint`: 3.09:1 light, 2.50:1 dark (#868). The
  // placeholder is held to the text bar on purpose: it is the only prompt the
  // empty composer shows.
  it.each([
    ["the placeholder", ".compose-input::placeholder"],
    ["the hint words", ".compose-foot__left"],
  ])("%s is legible on --paper-raised", (_what, selector) => {
    const token = must(/color:\s*var\((--[\w-]+)\)/.exec(block(cardCss, selector))?.[1], selector);
    expect(pair(token, "--paper-raised")).toBeGreaterThanOrEqual(4.5);
  });
});

describe("block()", () => {
  it("names a selector it cannot find", () => {
    expect(() => themeVars(".no-such-block")).toThrow("block not found: .no-such-block");
  });
});
