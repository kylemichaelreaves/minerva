// The Metrics surface's number formatting, written once (#889).
//
// Before this each view rounded its own: a 9,800 ms p95 read "9800ms" in
// Routes and "9.80s" in Requests, and a 0.4 ms span read "0" in one and
// "0.4ms" in the other. Every view now uses the Requests style.

export interface Duration {
  value: string;
  unit: "ms" | "s";
}

/** A duration in milliseconds as a number and a unit, kept apart so a view
 *  can set the unit small (`<small>ms</small>`).
 *
 *  Sub-millisecond keeps one decimal, under a second is whole ms, under ten
 *  seconds is s to two places, and above that s to one.
 *
 *  `scale` picks the unit and precision instead of `v` itself, so the ticks
 *  of one axis all read in the unit of its top tick. */
export function formatMs(v: number, scale: number = v): Duration {
  if (scale < 1000) {
    return { value: String(v < 1 ? Math.round(v * 10) / 10 : Math.round(v)), unit: "ms" };
  }
  return { value: (v / 1000).toFixed(scale < 10_000 ? 2 : 1), unit: "s" };
}

/** `formatMs` joined, for running text: `812ms`, `9.80s`. */
export function formatMsText(v: number): string {
  const d = formatMs(v);
  return `${d.value}${d.unit}`;
}

/** A ratio as a one-decimal percentage, without the sign: `0.191` → `19.1`. */
export function formatPct(ratio: number): string {
  return (ratio * 100).toFixed(1);
}

const pad = (n: number) => String(n).padStart(2, "0");

/** `HH:MM` in UTC; `seconds` adds `:SS`, `date` prefixes `MM-DD `. UTC
 *  because the whole surface is: a local date beside a UTC clock would be
 *  worse than either alone. */
export function utcStamp(t: number, opts: { date?: boolean; seconds?: boolean } = {}): string {
  const d = new Date(t * 1000);
  let out = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
  if (opts.seconds) out += `:${pad(d.getUTCSeconds())}`;
  if (opts.date) out = `${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${out}`;
  return out;
}
