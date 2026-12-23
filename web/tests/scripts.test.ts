// @vitest-environment node
import { describe, it, expect } from "vitest";
import { romanizeText, scriptForLang, scriptOf } from "~/utils/scripts";

describe("scriptForLang", () => {
  it.each(["grc", "heb", "ara"])("finds the script %s is written in", (lang) => {
    expect(scriptForLang(lang)?.lang).toBe(lang);
  });

  it.each(["deu", "lat", "eng", "fra"])("has none for %s, already in Latin letters", (lang) => {
    expect(scriptForLang(lang)).toBeUndefined();
  });
});

describe("scriptOf", () => {
  it.each([
    ["λόγος", "grc"],
    ["שָׁלוֹם", "heb"],
    ["كِتَابٌ", "ara"],
  ])("reads the script off %s", (text, lang) => {
    expect(scriptOf(text)?.lang).toBe(lang);
  });

  it("finds none in Latin text, composed or decomposed", () => {
    expect(scriptOf("Schröder".normalize("NFC"))).toBeUndefined();
    expect(scriptOf("Schröder".normalize("NFD"))).toBeUndefined();
  });
});

describe("romanizeText", () => {
  it("applies the word-initial rules to every word and keeps the spacing", () => {
    const greek = scriptOf("περὶ");
    expect(greek && romanizeText(greek, "περὶ  ῥητορικῆς")).toBe("peri  rhetorikes");
  });
});
