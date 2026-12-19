// Mobile-breakpoint detection signal. Returns true when the viewport
// is ≤ 768px wide, false otherwise; updates reactively as the window
// resizes (or the device rotates). Used by App.tsx to swap between
// desktop-shell and mobile-shell behavior — chiefly the sidebar
// drawer pattern and the mobile top-bar.

import { createSignal, onSettled } from "solid-js";

/** The widest viewport that gets the mobile shell. CSS cannot read a custom
 *  property inside a media query, so every stylesheet writes this number as a
 *  literal: `(max-width: 768px)` for mobile and `(min-width: 769px)` for
 *  desktop. tests/designTokens.test.ts fails on any other width near it
 *  (#898: a legacy 760px block disagreed with this one for years). */
export const MOBILE_MAX = 768;

const MOBILE_QUERY = `(max-width: ${MOBILE_MAX}px)`;

export function useMobile() {
  const [isMobile, setIsMobile] = createSignal(
    typeof window !== "undefined" && window.matchMedia(MOBILE_QUERY).matches,
  );

  onSettled(() => {
    const mq = window.matchMedia(MOBILE_QUERY);
    const handler = (e: MediaQueryListEvent) => setIsMobile(e.matches);
    mq.addEventListener("change", handler);
    return () => {
      mq.removeEventListener("change", handler);
    };
  });

  return isMobile;
}
