// The guards every global keyboard shortcut map needs (#885). Before this
// they existed three times with different coverage: one copy coerced
// `isContentEditable` for jsdom and one did not, one map checked modifiers
// and two did not, so ⌘F inside the Syntax overlay was swallowed as "toggle
// fields" and ⌘T over a selection as "translate".

/** True when the keystroke belongs to a form control or editable region
 *  and must not be hijacked by a page-level shortcut. */
export function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName.toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select") return true;
  // The lib types say boolean, but jsdom leaves isContentEditable
  // undefined at runtime — coerce so callers get a real boolean.
  // eslint-disable-next-line @typescript-eslint/no-unnecessary-type-conversion
  return Boolean(target.isContentEditable);
}

/** ⌥, ⌃ or ⌘ held: the keystroke is a chord meant for the browser or the OS.
 *  Shift is not counted — it is part of the character (`F` vs `f`). */
export function hasModifier(e: KeyboardEvent): boolean {
  return e.altKey || e.ctrlKey || e.metaKey;
}

/** `key` pressed on its own: no modifier (Shift included), not part of an
 *  IME composition, and not an auto-repeat. */
export function isPlainKey(e: KeyboardEvent, key: string): boolean {
  return e.key === key && !e.isComposing && !e.repeat && !hasModifier(e) && !e.shiftKey;
}
