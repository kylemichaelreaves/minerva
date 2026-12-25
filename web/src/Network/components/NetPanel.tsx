// The desktop Network panel's chrome, written once (#895): a titled head
// with its question and optional controls, then the body. Six panels each
// had their own copy, three as `<section data-panel>` and three as a bare
// `<div>`.

import type { JSX } from "@solidjs/web";

export function NetPanel(props: {
  /** The `data-panel` hook, which CSS and tests select on. */
  panel: string;
  title: string;
  question: JSX.Element;
  /** Controls at the head's right: a toggle, a segmented choice. */
  actions?: JSX.Element;
  children: JSX.Element;
}) {
  return (
    <section class="net-panel" data-panel={props.panel}>
      <div class="net-panel-head">
        <div>
          <div class="net-panel-title">{props.title}</div>
          <div class="net-panel-q">{props.question}</div>
        </div>
        {props.actions}
      </div>
      <div class="net-panel-body">{props.children}</div>
    </section>
  );
}

/** An SVG drawn at its wrapper's measured size, one user unit per pixel.
 *  `label` names the chart for a screen reader. */
export function FitSvg(props: { label: string; w: number; h: number; children: JSX.Element }) {
  return (
    <svg
      aria-label={props.label}
      width={props.w}
      height={props.h}
      viewBox={`0 0 ${props.w} ${props.h}`}
      style={{ display: "block" }}
    >
      {props.children}
    </svg>
  );
}
