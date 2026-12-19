// One open/close state for a trigger and the popup it owns (#897): outside
// click, Escape and focus return in one place, instead of each popup wiring
// `useClickOutside` and `useEscape` itself and getting a different subset.
//
// Escape returns focus to the trigger, because the popup it was in is gone
// and focus would otherwise fall to <body>. An outside click does not: the
// user just put focus where they wanted it.

import { createSignal, type Accessor } from "solid-js";
import { useClickOutside, type UseClickOutsideOptions } from "~/hooks/useClickOutside";
import { useEscape } from "~/hooks/useEscape";

export interface DisclosureOptions {
  /** Everything that counts as "inside": the trigger and the popup. */
  root: () => HTMLElement | undefined;
  /** Where focus goes back to on Escape. */
  trigger: () => HTMLElement | undefined;
  event?: NonNullable<UseClickOutsideOptions["event"]>;
}

export interface Disclosure {
  open: Accessor<boolean>;
  setOpen: (open: boolean) => void;
  toggle: () => void;
  /** Close; `returnFocus` (the default) puts focus back on the trigger. */
  close: (returnFocus?: boolean) => void;
}

export function createDisclosure(opts: DisclosureOptions): Disclosure {
  const [open, setOpen] = createSignal(false);

  const close = (returnFocus = true) => {
    setOpen(false);
    if (returnFocus) opts.trigger()?.focus();
  };

  useClickOutside(opts.root, open, () => close(false), { event: opts.event });
  // Gated on `open`: ungated, the listener claimed every Escape with the popup
  // closed, so a later listener (chat's Escape-to-landing) could not tell a
  // free Escape from one this had used.
  useEscape(() => close(), open);

  return {
    open,
    setOpen,
    toggle: () => setOpen((v) => !v),
    close,
  };
}
