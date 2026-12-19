// Every localStorage key the app uses, and the only code that touches
// localStorage (#884).
//
// Storage can throw on any call, not just on a full quota: blocked site data
// and some private modes throw on `getItem` itself. Each helper here turns
// that into "nothing saved" or a no-op, so a caller never needs its own
// try/catch, and no read can take down whatever it runs inside (the theme's
// first read runs inside `createSignal`).

/** The exact strings returning users' state is saved under. Changing one
 *  silently forgets that state; `readerTextScale`'s hyphen predates the
 *  `minerva:` convention and stays for that reason. */
export const STORAGE_KEYS = {
  theme: "minerva:theme",
  lastReader: "minerva:last-reader",
  lastConversation: "minerva:last-conversation",
  collapsedAuthors: "minerva:reader:collapsed-authors",
  readerTextScale: "minerva-reader-text-scale",
  highlightsPrefix: "minerva:highlights:",
} as const;

/** The stored string, or `null` when absent or when storage throws. */
export function readString(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/** Store `value`; a storage failure is dropped (persistence is best-effort). */
export function writeString(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Quota, private mode or blocked storage: the in-memory state still works.
  }
}

export function removeKey(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // As above.
  }
}

/** The stored JSON when it parses and passes `guard`, else `null`. */
export function readJson<T>(key: string, guard: (value: unknown) => value is T): T | null {
  const raw = readString(key);
  if (raw === null) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    return guard(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function writeJson(key: string, value: unknown): void {
  writeString(key, JSON.stringify(value));
}
