// Token gates for the design scales in styles/styles.css (#879, #898, #899,
// #908). Each scale exists because its literal values had drifted apart; a
// gate is what keeps the next literal from starting the drift again.
//
// These read source text rather than computed styles on purpose: a literal
// that happens to equal its token today still drifts the day the token is
// retuned.

import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";
import { MOBILE_MAX } from "../src/hooks/useMobile";

const SRC = "src";

function walk(dir: string, exts: string[]): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.isDirectory()) return walk(p, exts);
    return exts.some((x) => e.name.endsWith(x)) && !e.name.includes(".stories.") ? [p] : [];
  });
}

const cssFiles = walk(SRC, [".css"]);
const tsxFiles = walk(SRC, [".tsx", ".ts"]);

/** Source with comments blanked, so prose that quotes a literal is not a hit.
 *  Newlines are kept so line numbers still point at the right place. */
function code(path: string): string {
  return readFileSync(path, "utf8").replace(/\/\*[\s\S]*?\*\//g, (c) => c.replace(/[^\n]/g, " "));
}

type Hit = string;
function hits(
  files: string[],
  re: RegExp,
  keep: (line: string, file: string) => boolean = () => true,
): Hit[] {
  const out: Hit[] = [];
  for (const f of files) {
    code(f)
      .split("\n")
      .forEach((line, i) => {
        if (re.test(line) && keep(line, f))
          out.push(`${relative(SRC, f)}:${i + 1}: ${line.trim()}`);
      });
  }
  return out;
}

const TOKENS = "styles/styles.css";
const isTokenFile = (f: string) => relative(SRC, f) === TOKENS;

describe("--mono (#879)", () => {
  it("is the only monospace stack: no literal ui-monospace outside its definition", () => {
    const literal = hits(
      [...cssFiles, ...tsxFiles],
      /ui-monospace|SFMono-Regular|Menlo/,
      (line, f) => !(isTokenFile(f) && line.includes("--mono:")),
    );
    expect(literal).toEqual([]);
  });
});

describe("mobile breakpoint (#898)", () => {
  it("is one number, shared by the CSS and useMobile", () => {
    expect(MOBILE_MAX).toBe(768);
    const widths = hits(cssFiles, /@media[^{]*\b(max|min)-width:\s*\d+px/).flatMap((h) =>
      [...h.matchAll(/(max|min)-width:\s*(\d+)px/g)].map((m) => `${m[1]}-${m[2]}`),
    );
    // Mobile is ≤ MOBILE_MAX; desktop is ≥ MOBILE_MAX + 1. Anything else near
    // the boundary is a second breakpoint that disagrees with useMobile.
    const nearBoundary = widths.filter((w) => {
      const n = Number(w.split("-")[1]);
      return n >= 700 && n <= 800 && w !== `max-${MOBILE_MAX}` && w !== `min-${MOBILE_MAX + 1}`;
    });
    expect(nearBoundary).toEqual([]);
  });
});

describe("z-index scale (#899)", () => {
  // Below 10 a z-index orders siblings inside one component; those stay
  // literal. From 10 up it is an app-wide layer and must name one.
  //
  // `.syn` is itself a layer (`--z-toolbar`) and a stacking context, so the
  // three Syntax children above it compete only with each other.
  const LOCAL = ["Syntax/syntax.css"];
  it("uses a --z-* token for every layer from 10 up", () => {
    const literal = hits(
      cssFiles,
      /z-index:\s*\d{2,}/,
      (_l, f) => !LOCAL.includes(relative(SRC, f)),
    );
    expect(literal).toEqual([]);
  });
});

describe("motion tokens (#899)", () => {
  it("names every easing curve in styles.css", () => {
    expect(
      hits(cssFiles, /cubic-bezier\(/, (_l, f) => !isTokenFile(f) || !/--ease[\w-]*:/.test(_l)),
    ).toEqual([]);
  });

  it("uses --dur-* for the four common durations", () => {
    expect(
      hits(
        cssFiles,
        /\b(120|140|160|200)ms\b/,
        (l, f) => !(isTokenFile(f) && /--dur-[\w-]+:/.test(l)),
      ),
    ).toEqual([]);
  });
});

describe("uppercase label tracking (#899)", () => {
  // The two values more than 0.02em from any step, kept as written.
  const OUTLIERS = new Set(["0.04em", "0.05em", "0.22em"]);

  it("draws from the --tracking-* scale", () => {
    const off: string[] = [];
    for (const f of cssFiles) {
      const src = code(f);
      for (const m of src.matchAll(/\{([^{}]*)\}/g)) {
        const body = m[1] ?? "";
        if (!/text-transform:\s*uppercase/.test(body)) continue;
        for (const ls of body.matchAll(/letter-spacing:\s*([^;]+);/g)) {
          const v = (ls[1] ?? "").trim();
          if (!v.startsWith("var(--tracking-") && !OUTLIERS.has(v))
            off.push(`${relative(SRC, f)}: ${v}`);
        }
      }
    }
    expect(off).toEqual([]);
  });
});

describe("Reader popovers (#908)", () => {
  const term = code(join(SRC, "components/cards/termcard.css"));
  const ref = code(join(SRC, "components/cards/referencecard.css"));

  it("both sit on the Reader's paper and hairline", () => {
    for (const css of [term, ref]) {
      const head = css.slice(0, css.indexOf("}"));
      expect(head).toMatch(/background:\s*var\(--r-paper\);/);
      expect(head).toMatch(/border:\s*1px solid var\(--r-rule\);/);
    }
  });

  it("TermCard draws no global paper or rule", () => {
    expect(term).not.toMatch(/var\(--(paper|rule)\)/);
  });
});
