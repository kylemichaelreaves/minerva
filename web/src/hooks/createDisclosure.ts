// One open/close state for a trigger and the popup it owns (#897): outside
// click, Escape and focus return in one place, instead of each popup wiring
// `useClickOutside` and `useEscape` itself and getting a different subset.
//
// Escape returns focus to the trigger, because the popup it was in is gone
// and focus would otherwise fall to <body>. An outside click does not: the
// user just put focus where they wanted it.
//
// Two shapes (#981): the disclosure owns its open state (a chip and its
// menu), or the caller does and is told through `onClose` (PopoverCard, which
// is mounted only while open). Neither listener is live while the calling
// subtree is suspended.

import { createSignal, type Accessor } from "solid-js";
import { useClickOutside, type UseClickOutsideOptions } from "~/hooks/useClickOutside";
import { useEscape } from "~/hooks/useEscape";
import { useSuspendedSubtree } from "~/hooks/suspendedSubtree";

export interface DisclosureOptions {
  /** Everything that counts as "inside": the trigger and the popup. */
  root: () => HTMLElement | undefined;
  /** Where focus goes back to on Escape. Omit when there is no trigger to
   *  return to, as for a popover opened from a text anchor. */
  trigger?: () => HTMLElement | undefined;
  event?: NonNullable<UseClickOutsideOptions["event"]>;
  /** A target that is outside `root` but is not an outside click, such as
   *  the anchor whose own click opens or toggles the popup. */
  ignore?: NonNullable<UseClickOutsideOptions["ignore"]>;
  /** Caller-owned open state (#981). Given this, the disclosure keeps none of
   *  its own: `open` reads it, and closing is reported through `onClose`. */
  open?: Accessor<boolean>;
  /** Called on every close: Escape, an outside click, or `close()`. */
  onClose?: () => void;
  /** `false` leaves Escape to the caller. `Select` answers it in its own
   *  combobox keydown, so only the focused control closes (#981). */
  escape?: boolean;
}

export interface Disclosure {
  open: Accessor<boolean>;
  setOpen: (open: boolean) => void;
  toggle: () => void;
  /** Close; `returnFocus` (the default) puts focus back on the trigger. */
  close: (returnFocus?: boolean) => void;
}

export function createDisclosure(opts: DisclosureOptions): Disclosure {
  const [ownOpen, setOpen] = createSignal(false);
  const open: Accessor<boolean> = opts.open ?? ownOpen;

  const close = (returnFocus = true) => {
    setOpen(false);
    opts.onClose?.();
    if (returnFocus) opts.trigger?.()?.focus();
  };

  // Suspension is folded in here because `useClickOutside` stays
  // context-free for `Select`, which must stay live while the Reader behind
  // it is suspended (#352). `useEscape` reads the context itself, so the two
  // listeners now answer to the same gate.
  const suspended = useSuspendedSubtree();
  useClickOutside(
    opts.root,
    () => open() && !suspended(),
    () => close(false),
    {
      event: opts.event,
      ignore: opts.ignore,
    },
  );
  // Gated on `open`: ungated, the listener claimed every Escape with the popup
  // closed, so a later listener (chat's Escape-to-landing) could not tell a
  // free Escape from one this had used.
  if (opts.escape !== false) useEscape(() => close(), open);

  return {
    open,
    setOpen,
    toggle: () => setOpen((v) => !v),
    close,
  };
}
