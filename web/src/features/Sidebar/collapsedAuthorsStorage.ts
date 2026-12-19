import { STORAGE_KEYS, readJson, writeJson } from "~/utils/storage";

const isArray = (v: unknown): v is unknown[] => Array.isArray(v);

export function loadCollapsedAuthors(): Set<string> {
  // Non-string entries are dropped rather than rejecting the whole list.
  const saved = readJson(STORAGE_KEYS.collapsedAuthors, isArray) ?? [];
  return new Set(saved.filter((x): x is string => typeof x === "string"));
}

export function saveCollapsedAuthors(set: Set<string>): void {
  writeJson(STORAGE_KEYS.collapsedAuthors, [...set]);
}
