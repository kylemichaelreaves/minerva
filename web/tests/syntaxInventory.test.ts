// @vitest-environment node
import { describe, expect, it } from "vitest";
import { closedInventory, group } from "~/Syntax/corrections/inventory";
import { RELATIONS } from "~/Syntax/corrections/relations";
import { POS } from "~/Syntax/corrections/pos";

// #886: the relation and part-of-speech inventories were one module written
// twice, and their filters had drifted. Relations matched the query against
// the name case-SENSITIVELY, which nothing showed while every deprel was
// lower case. A closed inventory is now built once.

const SAMPLE = closedInventory([
  group("Core", [
    ["nsubj", "nominal subject"],
    ["acl:relCl", "a mixed-case subtype"],
  ]),
  group("Other", [["dep", "Unspecified"]]),
]);

describe("closedInventory", () => {
  it("lists every entry in group order", () => {
    expect(SAMPLE.all.map((e) => e.name)).toEqual(["nsubj", "acl:relCl", "dep"]);
  });

  it("answers membership and glosses exactly, never by case", () => {
    expect(SAMPLE.has("acl:relCl")).toBe(true);
    expect(SAMPLE.has("acl:relcl")).toBe(false);
    expect(SAMPLE.gloss("nsubj")).toBe("nominal subject");
    expect(SAMPLE.gloss("NSUBJ")).toBeUndefined();
  });

  it("filters names and glosses case-insensitively on both sides", () => {
    const names = (q: string) => SAMPLE.filter(q).flatMap((g) => g.rows.map((r) => r.name));
    expect(names("relcl")).toEqual(["acl:relCl"]);
    expect(names("RELCL")).toEqual(["acl:relCl"]);
    expect(names("unspecified")).toEqual(["dep"]);
  });

  it("returns the groups unchanged on an empty query, and drops emptied groups", () => {
    expect(SAMPLE.filter("  ")).toEqual(SAMPLE.groups);
    expect(SAMPLE.filter("dep").map((g) => g.title)).toEqual(["Other"]);
  });
});

describe("the two inventories agree on how they filter", () => {
  it("finds a relation by an upper-case query, as POS does", () => {
    const rel = RELATIONS.filter("NSUBJ:PASS").flatMap((g) => g.rows.map((r) => r.name));
    expect(rel).toEqual(["nsubj:pass"]);
    const pos = POS.filter("propn").flatMap((g) => g.rows.map((r) => r.name));
    expect(pos).toEqual(["PROPN"]);
  });
});
