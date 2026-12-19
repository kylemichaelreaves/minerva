// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  UNVERIFIED_METHODS,
  VERIFICATION_METHODS,
  VERIFIED_METHODS,
  sumMethods,
} from "~/Network/constants";

// #896: the mobile coverage drilldown hard-coded which methods count as
// verified by literal key, apart from the method list the desktop panel
// draws. The grouping now sits beside that list, and must partition it.
describe("the verified / unverified grouping", () => {
  it("covers every method exactly once", () => {
    const grouped = [...VERIFIED_METHODS, ...UNVERIFIED_METHODS];
    expect(new Set(grouped).size).toBe(grouped.length);
    expect([...grouped].sort()).toEqual([...VERIFICATION_METHODS].sort());
  });

  it("sums a row's parts over a group", () => {
    const parts = {
      manual: 1,
      rule_strong: 2,
      "rule+embed": 4,
      "rule+embed+llm": 8,
      rule_weak: 16,
    };
    expect(sumMethods(parts, VERIFIED_METHODS)).toBe(11);
    expect(sumMethods(parts, UNVERIFIED_METHODS)).toBe(20);
  });
});
