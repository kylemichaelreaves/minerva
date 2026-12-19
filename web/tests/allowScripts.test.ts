// @vitest-environment node
//
// npm 11.21+ blocks dependency install scripts that `allowScripts` in
// package.json does not cover, and only warns about it (#949). CI pins npm
// 11.12.1, which ignores the field and runs every script, so a new install
// script would arrive unreviewed on CI and be silently skipped on a newer
// npm. This keeps the two in step: every locked package with an install
// script carries an explicit decision.

import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const pkg = JSON.parse(readFileSync("package.json", "utf8")) as {
  allowScripts?: Record<string, boolean>;
};
const lock = JSON.parse(readFileSync("package-lock.json", "utf8")) as {
  packages: Record<string, { hasInstallScript?: boolean }>;
};

/** `node_modules/a/node_modules/@scope/b` → `@scope/b`. */
const nameOf = (path: string) =>
  path.slice(path.lastIndexOf("node_modules/") + "node_modules/".length);

describe("allowScripts (#949)", () => {
  const withScripts = Object.entries(lock.packages)
    .filter(([path, p]) => path !== "" && p.hasInstallScript === true)
    .map(([path]) => nameOf(path));
  const decided = Object.keys(pkg.allowScripts ?? {});

  it("has a decision for every locked package with an install script", () => {
    expect(withScripts.length).toBeGreaterThan(0);
    expect(withScripts.filter((n) => !decided.includes(n))).toEqual([]);
  });

  it("has no decision for a package that no longer has one", () => {
    expect(decided.filter((n) => !withScripts.includes(n))).toEqual([]);
  });
});
