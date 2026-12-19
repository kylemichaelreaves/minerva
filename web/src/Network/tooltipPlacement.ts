// Where a Network tooltip goes: right of its anchor, flipping to the left
// when it would overflow, and clamped to the panel vertically (#895). The
// arc and matrix tooltips each had a copy, and the arc's never clamped
// `top`, so a hover near the bottom of the stage drew it off the panel.

/** The Network tooltips' size. The height is the matrix tooltip's five
 *  lines; the arc's four fit inside it, so the clamp errs a line early. */
export const TIP_W = 240;
export const TIP_H = 110;

export interface TooltipBox {
  /** The anchor's left and right edges: a cell's span, or the cursor
   *  (`x0 === x1`). */
  x0: number;
  x1: number;
  /** The tooltip's wanted top, before clamping. */
  y: number;
  /** The panel the tooltip must stay inside. */
  w: number;
  h: number;
  tipW: number;
  tipH: number;
  /** Space between the anchor and the tooltip. */
  gap: number;
}

export function flipTooltip(b: TooltipBox): { left: number; top: number } {
  const right = b.x1 + b.gap;
  const left = right + b.tipW > b.w ? Math.max(0, b.x0 - b.gap - b.tipW) : right;
  const top = Math.max(0, Math.min(b.y, b.h - b.tipH));
  return { left, top };
}
