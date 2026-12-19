/** `list` with `item` added if absent, removed if present. Never mutates.
 *  A missing list is an empty one. */
export function toggleIn<T>(list: readonly T[] | undefined, item: T): T[] {
  const cur = list ?? [];
  return cur.includes(item) ? cur.filter((x) => x !== item) : [...cur, item];
}
