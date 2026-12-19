import { describe, expect, it } from "vitest";
import { hasModifier, isEditableTarget, isPlainKey } from "~/utils/keys";

// #885: the editable-target and modifier guards every global shortcut map
// needs, in one place instead of three drifted copies.

const key = (init: KeyboardEventInit) => new KeyboardEvent("keydown", init);

describe("isEditableTarget", () => {
  it("is true for form controls and editable regions, false otherwise", () => {
    for (const tag of ["input", "textarea", "select"]) {
      expect(isEditableTarget(document.createElement(tag))).toBe(true);
    }
    const editable = document.createElement("div");
    Object.defineProperty(editable, "isContentEditable", { value: true });
    expect(isEditableTarget(editable)).toBe(true);
    expect(isEditableTarget(document.createElement("div"))).toBe(false);
    expect(isEditableTarget(document)).toBe(false);
    expect(isEditableTarget(null)).toBe(false);
  });
});

describe("hasModifier", () => {
  it("is true for ⌥, ⌃ and ⌘ — Shift is part of the character, not a chord", () => {
    expect(hasModifier(key({ key: "f" }))).toBe(false);
    expect(hasModifier(key({ key: "F", shiftKey: true }))).toBe(false);
    for (const mod of ["altKey", "ctrlKey", "metaKey"] as const) {
      expect(hasModifier(key({ key: "f", [mod]: true }))).toBe(true);
    }
  });
});

describe("isPlainKey", () => {
  it("matches the key with no modifier, no IME composition and no auto-repeat", () => {
    expect(isPlainKey(key({ key: "Escape" }), "Escape")).toBe(true);
    expect(isPlainKey(key({ key: "Enter" }), "Escape")).toBe(false);
    expect(isPlainKey(key({ key: "Escape", repeat: true }), "Escape")).toBe(false);
    expect(isPlainKey(key({ key: "Escape", isComposing: true }), "Escape")).toBe(false);
    for (const mod of ["altKey", "ctrlKey", "metaKey", "shiftKey"] as const) {
      expect(isPlainKey(key({ key: "Escape", [mod]: true }), "Escape")).toBe(false);
    }
  });
});
