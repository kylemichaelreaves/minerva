import type { useConversations } from "~/features/conversations/conversationsCtrl";
import type { useReader } from "~/Reader/readerCtrl";
import type { useRouting } from "~/routing";
import type { useTheme } from "~/theme";

export interface RouteContextProps {
  routing: ReturnType<typeof useRouting>;
  conversations: ReturnType<typeof useConversations>;
  reader: ReturnType<typeof useReader>;
  themeApi: ReturnType<typeof useTheme>;
  scrolled: () => boolean;
  sidebarCollapsed: () => boolean;
  setSidebarCollapsed: (v: boolean | ((c: boolean) => boolean)) => void;
  conversationTitle: () => string | null;
  openSourceInReader: (workTitle: string, chunkId: string) => void;
  onScrollChange: (scrolled: boolean) => void;
  marginNotes: boolean;
  /** The chat route registers whether its thread may be followed (mounted,
   *  and no landing flight running), and `null` on unmount. The document is
   *  the thread's scroller (#851), so stick-to-bottom scrolls the window, and
   *  must leave it alone while the window also holds the Reader, a side route,
   *  or a landing that is still leaving. */
  followThread?: (canFollow: (() => boolean) | null) => void;
}
