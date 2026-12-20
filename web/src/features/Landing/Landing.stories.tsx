import type { Meta, StoryObj } from "storybook-solidjs-vite";
import Landing from "~/features/Landing";
import type { LandingStats } from "~/api/landingApi";
import { withTheme } from "../../../.storybook/decorators";

// The stats line under the composer fetches `/api/landing/stats` itself. Left
// alone, that reached the developer's local backend: the story showed their
// corpus's counts, or "—" with no server running (#993). Answered from a
// fixture at module load, the TermCard.stories.tsx pattern.
const SAMPLE_STATS: LandingStats = { authors: 52, works: 866, xrefs: 65_899 };

const ORIGINAL_FETCH = globalThis.fetch.bind(globalThis);
function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  return input instanceof URL ? input.href : input.url;
}

globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
  const url = urlOf(input);
  if (url.includes("/api/landing/stats")) {
    return new Response(JSON.stringify(SAMPLE_STATS), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  }
  return ORIGINAL_FETCH(input, init);
};

const meta: Meta<typeof Landing> = {
  title: "Chat/Landing",
  component: Landing,
  parameters: {
    layout: "fullscreen",
  },
  args: {
    onSubmit: (text: string) => {
      console.debug("Landing onSubmit", text);
    },
  },
};
export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const Dark: Story = {
  decorators: [withTheme("dark")],
  globals: { backgrounds: { value: "paper-dark" } },
};

// Mobile (iPhone 14, 390×844). The hero collapses to the monogram, the
// composer pills wrap to two rows, and the doors (Read / Citations /
// Network / Concordance / Observability) sit under the composer as a
// 2-column grid, since the header has no room for them. Design 1a (#360)
// put the Atlas at the top here; the landing redesign moved the Atlas to the
// Network page and the doors into the desktop header. The redesign's mocks
// live on the "Minerva landing redesign" Claude Design canvas (option B).
export const Mobile: Story = {
  globals: {
    viewport: { value: "iphone14" },
  },
};

// 375×812 narrow check per design 1b — paraphrases shorten on pills
// 2 and 4, monogram shrinks 52→44, gutters 20→16. No layout breaks.
export const MobileNarrow: Story = {
  globals: {
    viewport: { value: "iphoneSE" },
  },
};
