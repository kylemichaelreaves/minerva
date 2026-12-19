import { Show, createSignal, onCleanup, untrack, type Accessor } from "solid-js";
import type { JSX } from "@solidjs/web";
import { MobileSheet } from "~/components/shell/MobileSheet";
import { useIsMobile, useMobileShellOptional } from "~/components/shell/MobileShellContext";

/** Whether the filters sheet is open, and the viewport it decides by. */
export interface FilterSheetState {
  isMobile: Accessor<boolean>;
  open: Accessor<boolean>;
  setOpen: (open: boolean) => void;
}

/** The filters sheet's state: the shell's, so every surface shares one sheet
 *  and the top bar's Filters action reaches it, or a local signal outside the
 *  shell (tests, stories). Call once per page, in its body, and pass it to
 *  both the `FilterSheet` and whatever opens it.
 *
 *  The page's unmount closes the shell's sheet. The flag outlives the page,
 *  and a sheet left open by the browser's back button would otherwise open
 *  itself on the next surface that reads it. */
export function useFilterSheet(): FilterSheetState {
  const shell = useMobileShellOptional();
  const isMobile = useIsMobile();
  if (shell) {
    // Deferred: Solid 2 refuses a signal write inside the disposing owner
    // (REACTIVE_WRITE_IN_OWNED_SCOPE). A microtask later the page is gone,
    // and nothing can have reopened the sheet in between.
    onCleanup(() => queueMicrotask(() => shell.setFiltersSheetOpen(false)));
    return { isMobile, open: shell.filtersSheetOpen, setOpen: shell.setFiltersSheetOpen };
  }
  const [open, setOpen] = createSignal(false);
  return { isMobile, open, setOpen };
}

/** Desktop: inline filters. Mobile: same content in a bottom sheet, with an
 *  optional `footer` below it (the sheet's own actions), the two wrapped in
 *  `bodyClass` when one is given. */
export function FilterSheet(props: {
  title?: string;
  /** From `useFilterSheet`, when the page also opens the sheet itself. */
  state?: FilterSheetState;
  footer?: JSX.Element;
  bodyClass?: string;
  children: JSX.Element;
}) {
  // Read once: the state object is fixed for the component's life, and its
  // accessors are what the JSX below tracks.
  const state = untrack(() => props.state) ?? useFilterSheet();
  const body = () =>
    props.bodyClass === undefined ? (
      <>
        {props.children}
        {props.footer}
      </>
    ) : (
      <div class={props.bodyClass}>
        {props.children}
        {props.footer}
      </div>
    );
  return (
    <>
      <Show when={!state.isMobile()}>{props.children}</Show>
      <MobileSheet
        open={state.isMobile() && state.open()}
        title={props.title ?? "Filters"}
        onClose={() => state.setOpen(false)}
      >
        {body()}
      </MobileSheet>
    </>
  );
}
