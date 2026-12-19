// A closed inventory: the only values a correction picker may write (#886).
//
// Relations and parts of speech each had this module, written twice, and
// the copies had drifted: the relation filter matched the query against the
// name case-sensitively and the part-of-speech filter did not. Built once,
// both inventories now behave the same way.
//
// Two different rules about case, both on purpose:
// - The FILTER ignores case on both sides, so a corrector typing "propn"
//   finds `PROPN` and "relcl" finds a mixed-case subtype.
// - MEMBERSHIP (`has`) and `gloss` are exact. The picker only ever emits the
//   canonical spelling, so a value in any other case did not come from the
//   picker and is refused rather than coerced.

export interface InventoryEntry {
  /** The value as written to storage and to CoNLL-U. */
  name: string;
  /** One-line gloss, shown beside the name in the picker. */
  gloss: string;
}

export interface InventoryGroup {
  title: string;
  rows: InventoryEntry[];
}

export interface ClosedInventory {
  /** In display order. Groups follow the UD taxonomy, not the alphabet. */
  groups: InventoryGroup[];
  all: InventoryEntry[];
  has: (name: string) => boolean;
  gloss: (name: string) => string | undefined;
  /** The groups filtered by a substring of the name or gloss, keeping group
   *  order and dropping groups that end up empty. Substring rather than
   *  prefix: a corrector reaching for `expl:pv` types "pv", and one who wants
   *  a passive types "pass" and wants both `nsubj:pass` and `aux:pass`. */
  filter: (query: string) => InventoryGroup[];
}

/** One group, written as `[name, gloss]` pairs. */
export function group(title: string, pairs: [string, string][]): InventoryGroup {
  return { title, rows: pairs.map(([name, gloss]) => ({ name, gloss })) };
}

export function closedInventory(groups: InventoryGroup[]): ClosedInventory {
  const all = groups.flatMap((g) => g.rows);
  const byName = new Map(all.map((e) => [e.name, e]));
  const matches = (e: InventoryEntry, q: string) =>
    e.name.toLowerCase().includes(q) || e.gloss.toLowerCase().includes(q);

  return {
    groups,
    all,
    has: (name) => byName.has(name),
    gloss: (name) => byName.get(name)?.gloss,
    filter: (query) => {
      const q = query.trim().toLowerCase();
      if (q === "") return groups;
      return groups
        .map((g) => ({ title: g.title, rows: g.rows.filter((e) => matches(e, q)) }))
        .filter((g) => g.rows.length > 0);
    },
  };
}
