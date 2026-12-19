import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STORAGE_KEYS, readJson, readString, removeKey, writeString } from "~/utils/storage";

// #884: one module owns every localStorage key and every try/catch. Storage
// that throws (blocked site data, Safari private mode, quota) must degrade to
// "nothing saved", never to an exception in the caller.

function storageThrows() {
  const boom = () => {
    throw new DOMException("blocked", "SecurityError");
  };
  vi.spyOn(localStorage, "getItem").mockImplementation(boom);
  vi.spyOn(localStorage, "setItem").mockImplementation(boom);
  vi.spyOn(localStorage, "removeItem").mockImplementation(boom);
}

describe("utils/storage", () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("keeps every existing key string, including the hyphenated one", () => {
    // Returning users' saved state lives under these exact strings.
    expect(STORAGE_KEYS).toEqual({
      theme: "minerva:theme",
      lastReader: "minerva:last-reader",
      lastConversation: "minerva:last-conversation",
      collapsedAuthors: "minerva:reader:collapsed-authors",
      readerTextScale: "minerva-reader-text-scale",
      highlightsPrefix: "minerva:highlights:",
    });
  });

  it("round-trips strings and removes them", () => {
    writeString(STORAGE_KEYS.theme, "dark");
    expect(readString(STORAGE_KEYS.theme)).toBe("dark");
    removeKey(STORAGE_KEYS.theme);
    expect(readString(STORAGE_KEYS.theme)).toBeNull();
  });

  it("reads JSON through a guard and rejects what fails it", () => {
    const isStrings = (v: unknown): v is string[] =>
      Array.isArray(v) && v.every((x) => typeof x === "string");
    localStorage.setItem("k", JSON.stringify(["a", "b"]));
    expect(readJson("k", isStrings)).toEqual(["a", "b"]);
    localStorage.setItem("k", JSON.stringify([1]));
    expect(readJson("k", isStrings)).toBeNull();
    localStorage.setItem("k", "{not json");
    expect(readJson("k", isStrings)).toBeNull();
    expect(readJson("absent", isStrings)).toBeNull();
  });

  it("treats storage that throws as empty, and never throws itself", () => {
    storageThrows();
    expect(readString(STORAGE_KEYS.theme)).toBeNull();
    expect(readJson(STORAGE_KEYS.lastReader, (_v): _v is object => true)).toBeNull();
    expect(() => writeString(STORAGE_KEYS.theme, "dark")).not.toThrow();
    expect(() => removeKey(STORAGE_KEYS.theme)).not.toThrow();
  });
});
