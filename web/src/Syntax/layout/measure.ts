// Token widths for the arc diagram's row.
//
// Arc endpoints are token centres, so every x-position in the diagram depends
// on a real glyph advance. The rest of this codebase estimates width as
// `chars × 0.55 × fontSize` (see `utils/atlasGeometry.ts`), which is fine for
// a chronology label that only has to avoid its neighbour. It is not fine
// here: German diacritics and polytonic Greek measure unpredictably, and an
// arc that lands a few pixels off the token it points at reads as a bug.
//
// So the widths are read from a hidden probe row rendered in the real font
// (`probeWidths`). `ArcDiagram` re-reads them once `document.fonts.ready`
// settles: measuring against fallback metrics places every arc wrong on first
// paint and then snaps.

/** Horizontal gap between adjacent token boxes, in px. Must equal the `gap`
 *  on `.syn-toks`, which is the layout this arithmetic predicts. */
export const TOKEN_GAP = 18;

/** Horizontal padding on `.syn-tok`, which the probe (a bare `.syn-form`)
 *  does not carry. Without it every row underestimates its own width by 8px
 *  per token and the last few overflow the measure. */
export const TOKEN_PAD_X = 8;

/**
 * Read each probe cell's width out of *probe*, keyed by its `data-probe`
 * token id.
 *
 * `getBoundingClientRect().width`, not `offsetWidth`: the latter rounds to a
 * whole pixel while the flex row it stands in for lays out in fractional
 * ones, and the diagram accumulates these widths left to right. The error is
 * ~0.8px per token — invisible on one, ~8px by the end of a ten-token row,
 * which is where an arrowhead stops landing on the glyph it points at (#142).
 */
export function probeWidths(probe: HTMLElement): Map<number, number> {
  const out = new Map<number, number>();
  for (const cell of Array.from(probe.querySelectorAll<HTMLElement>("[data-probe]"))) {
    out.set(Number(cell.dataset.probe), cell.getBoundingClientRect().width);
  }
  return out;
}
