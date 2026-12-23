// Hover-to-transliterate wrapper for words on the Concordance page. Reuses
// the Reader's romanizers (`utils/scripts`) and the shared HoverTip popover,
// so hovering a Greek, Hebrew or Arabic lemma or surface form reveals its
// Latin transliteration — the same affordance the Reader gives over running
// text.
//
// Latin-script text (German / Latin / English lemmas, ASCII surface forms)
// renders untouched: no wrapper, no tooltip. The script is read off each text
// rather than the page language, so a mixed list shows tooltips only on the
// rows that need one.

import { Show } from "solid-js";
import { HoverTip } from "~/components/primitives/HoverTip";
import { romanizeText, scriptOf } from "~/utils/scripts";

export function Romanizable(props: { text: string }) {
  const latin = () => {
    const script = scriptOf(props.text);
    return script && romanizeText(script, props.text);
  };
  return (
    // An empty romanization (a lone hamza) gets no tooltip, as in the Reader.
    <Show when={latin()} fallback={<>{props.text}</>}>
      {(body) => <HoverTip body={body()}>{props.text}</HoverTip>}
    </Show>
  );
}
