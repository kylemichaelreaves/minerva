import { describe, expect, it } from "vitest";
import { isDrilldown, surfaceOf, type Route } from "~/routing";

// #883: one classification of route kinds into the surface that renders
// them, instead of four predicate memos in App and parallel if-chains in
// the mobile top bar — each of which a new kind could fall through.

const route = (kind: string) => ({ kind }) as Route;

describe("surfaceOf", () => {
  it.each([
    ["landing", "landing"],
    ["conversation", "chat"],
    ["reader", "reader"],
    ["refs", "refs"],
    ["refs-review", "refs"],
    ["network", "network"],
    ["network-arc", "network"],
    ["network-coverage", "network"],
    ["concordance", "concordance"],
    ["concordance-lemma", "concordance"],
    ["metrics", "metrics"],
  ])("puts %s on the %s surface", (kind, surface) => {
    expect(surfaceOf(route(kind))).toBe(surface);
  });
});

describe("isDrilldown", () => {
  it("is true only for the network drilldowns, which carry their own back bar", () => {
    expect(isDrilldown(route("network-arc"))).toBe(true);
    expect(isDrilldown(route("network-coverage"))).toBe(true);
    expect(isDrilldown(route("network"))).toBe(false);
    expect(isDrilldown(route("refs-review"))).toBe(false);
  });
});
