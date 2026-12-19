import { render, screen } from "@solidjs/testing-library";
import { fireEvent } from "./helpers/settledFireEvent";
import { createSignal } from "solid-js";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type * as syntaxApi from "~/api/syntaxApi";
import type { ChunkSyntax, SyntaxToken } from "~/api/syntaxApi";
import { SyntaxOverlay } from "~/Syntax";

// What survives a chunk change.
//
// `SyntaxRoute` re-fetches instead of re-mounting when the chunk changes, so
// every signal in the overlay outlives the passage it was set on. State that
// does not honour that reads as a broken parse: a sentence index the new
// chunk does not have renders "No syntax for this passage" over a chunk that
// parsed perfectly well (#141).

const tok = (id: number, form: string, head: number | null, deprel: string): SyntaxToken => ({
  id,
  form,
  lemma: null,
  upos: null,
  xpos: null,
  feats: null,
  misc: null,
  head,
  deprel,
  start: id,
  end: id + 1,
  corrected: false,
});

/** Three sentences, so the reader can be somewhere other than the first. */
const long: ChunkSyntax = {
  chunk_id: "long",
  sentences: [
    { sent_ord: 0, tokens: [tok(1, "erste", 0, "root")] },
    { sent_ord: 1, tokens: [tok(1, "zweite", 0, "root")] },
    { sent_ord: 2, tokens: [tok(1, "dritte", 0, "root")] },
  ],
  corrections: [],
};

/** One sentence — so sentence 3 does not exist here. */
const short: ChunkSyntax = {
  chunk_id: "short",
  sentences: [{ sent_ord: 0, tokens: [tok(1, "allein", 0, "root")] }],
  corrections: [],
};

/** "Gott lebt hier": token 1 may hang from 2 or 3, never from the root (2
 *  holds it). Enough tree for a lift to have somewhere to go. */
const pair: ChunkSyntax = {
  chunk_id: "pair",
  sentences: [
    {
      sent_ord: 0,
      tokens: [tok(1, "Gott", 2, "nsubj"), tok(2, "lebt", 0, "root"), tok(3, "hier", 2, "advmod")],
    },
  ],
  corrections: [],
};

const chunks: Record<string, ChunkSyntax> = { long, short, pair };

vi.mock("~/api/syntaxApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("~/api/syntaxApi")>()),
  fetchChunkSyntax: vi.fn<typeof syntaxApi.fetchChunkSyntax>((id) => {
    const doc = chunks[id];
    return doc ? Promise.resolve(doc) : Promise.reject(new Error(`no fixture for ${id}`));
  }),
  postCorrection: vi.fn<typeof syntaxApi.postCorrection>((chunkId, req) =>
    Promise.resolve({
      id: 7,
      chunk_id: chunkId,
      sent_ord: req.sentOrd,
      token: { ...tok(req.tokId, "erste", 0, "root"), upos: req.toVal, corrected: true },
      corrections: 1,
    }),
  ),
  deleteCorrection: vi.fn<typeof syntaxApi.deleteCorrection>(() => Promise.resolve()),
}));

/** Mount the overlay on a chunk the test can change under it. */
function mount(): { goTo: (id: string) => void } {
  const [chunkId, setChunkId] = createSignal("long");
  render(() => <SyntaxOverlay chunkId={chunkId()} onClose={() => undefined} />);
  return {
    goTo: (id) => {
      setChunkId(id);
    },
  };
}

/** A token's form appears twice — once in the row, once in the hidden probe. */
const showsToken = (form: string): boolean => screen.queryAllByText(form).length > 0;

describe("<SyntaxOverlay /> across a chunk change", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("does not strand the reader on a sentence the new chunk does not have", async () => {
    const { goTo } = mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowDown" });
    fireEvent.keyDown(window, { key: "ArrowDown" });
    expect(showsToken("dritte")).toBe(true);

    goTo("short");
    await screen.findAllByText("allein");

    // Before the fix `sentOrd` was still 2, no sentence matched, and the
    // overlay reported a parse failure for a chunk that parsed fine.
    expect(screen.queryByText("No syntax for this passage.")).toBeNull();
  });

  it("closes the relation picker left open on the previous chunk", async () => {
    const { goTo } = mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowRight" }); // focus the first token
    fireEvent.keyDown(window, { key: "l" }); // open the picker on it
    expect(screen.queryByLabelText("Filter relations")).not.toBeNull();

    goTo("short");
    await screen.findAllByText("allein");

    // The picker names the word it is relabelling. Left open, it is offering
    // to relabel a word that is no longer on screen.
    expect(screen.queryByLabelText("Filter relations")).toBeNull();
  });

  it("closes the part-of-speech picker left open on the previous chunk", async () => {
    // Same hazard as the relation picker: `picker` is chunk-scoped, and one
    // signal holds both modes, so this is the other half of that guard (#253).
    const { goTo } = mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "p" });
    expect(screen.queryByLabelText("Filter parts of speech")).not.toBeNull();

    goTo("short");
    await screen.findAllByText("allein");

    expect(screen.queryByLabelText("Filter parts of speech")).toBeNull();
  });

  it("opens only one picker at a time", async () => {
    // `picker` is a single mode rather than a boolean per picker, so the two
    // cannot both be mounted over the same token.
    mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "l" });
    expect(screen.queryByLabelText("Filter relations")).not.toBeNull();
    expect(screen.queryByLabelText("Filter parts of speech")).toBeNull();

    // The overlay ignores shortcuts while a picker is open, so close it first —
    // which is itself the behaviour that keeps the two from stacking.
    fireEvent.keyDown(screen.getByLabelText("Filter relations"), { key: "Escape" });
    fireEvent.keyDown(window, { key: "p" });

    expect(screen.queryByLabelText("Filter parts of speech")).not.toBeNull();
    expect(screen.queryByLabelText("Filter relations")).toBeNull();
  });

  it("retags a token end to end and shows the new tag with its provenance", async () => {
    // The wiring the unit tests cannot see: P opens the picker, commit calls
    // the store, the store's replay updates the tree, and the inspector reads
    // the retag's `fromVal` back out as "was ADV" (#253).
    mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "p" });
    const filter = screen.getByLabelText("Filter parts of speech");
    fireEvent.input(filter, { target: { value: "propn" } });
    fireEvent.keyDown(filter, { key: "Enter" });

    // The picker closes and the inspector comes back with the new tag. The
    // tag and its gloss live in sibling spans, so match on the panel's text.
    await vi.waitFor(() => {
      const panel = document.querySelector("aside.syn-panel");
      expect(panel?.textContent).toContain("PROPN");
      expect(panel?.textContent).toContain("proper noun");
    });
    expect(screen.queryByLabelText("Filter parts of speech")).toBeNull();

    const { postCorrection } = await import("~/api/syntaxApi");
    expect(postCorrection).toHaveBeenCalledWith("long", {
      sentOrd: 0,
      tokId: 1,
      kind: "upos",
      toVal: "PROPN",
    });
  });

  it("opens the part-of-speech picker from the inspector's Retag button", async () => {
    mount();
    await screen.findAllByText("erste");

    // Clicking a token selects it, which is what opens the inspector. Target
    // `.syn-tok` rather than the text: the form also appears in the hidden
    // measurement probe, which is not clickable.
    const token = document.querySelector(".syn-tok");
    if (token === null) throw new Error("no token rendered");
    fireEvent.click(token);

    fireEvent.click(await screen.findByRole("button", { name: /Retag/ }));

    expect(screen.queryByLabelText("Filter parts of speech")).not.toBeNull();
  });

  it("cancels a retag on Escape without touching the tree", async () => {
    mount();
    await screen.findAllByText("erste");

    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "p" });
    fireEvent.keyDown(screen.getByLabelText("Filter parts of speech"), { key: "Escape" });

    expect(screen.queryByLabelText("Filter parts of speech")).toBeNull();
    const { postCorrection } = await import("~/api/syntaxApi");
    expect(postCorrection).not.toHaveBeenCalled();
  });

  it("shows the server's own reason when it refuses the chunk", async () => {
    // The 400 `load_or_parse` raises for a non-German chunk (#231, #235).
    const { fetchChunkSyntax } = await import("~/api/syntaxApi");
    vi.mocked(fetchChunkSyntax).mockRejectedValueOnce(
      new (await import("~/api/client")).ApiError(
        "syntax parsing is deu-only; chunk 'rep-509d' is 'eng'",
        400,
      ),
    );

    render(() => <SyntaxOverlay chunkId="rep-509d" onClose={() => undefined} />);

    expect(
      await screen.findByText("syntax parsing is deu-only; chunk 'rep-509d' is 'eng'"),
    ).toBeTruthy();
  });

  it("reaches an error state at all when the fetch fails", async () => {
    // #235 assumed a failed GET rendered the generic line. It rendered
    // nothing: the header and footer read the tree unconditionally, `doc()`
    // throws on an errored resource, and the throw abandoned the update that
    // would have settled it — so the overlay sat on "Parsing…" indefinitely,
    // for a 400 and a 502 alike.
    const { fetchChunkSyntax } = await import("~/api/syntaxApi");
    vi.mocked(fetchChunkSyntax).mockRejectedValueOnce(
      new (await import("~/api/client")).ApiError("502 Bad Gateway", 502),
    );

    render(() => <SyntaxOverlay chunkId="whatever" onClose={() => undefined} />);

    expect(await screen.findByText("Could not load syntax for this passage.")).toBeTruthy();
    expect(screen.queryByText("Parsing…")).toBeNull();
  });
});

describe("<SyntaxOverlay /> global keys (#885)", () => {
  const fieldsToggle = () =>
    screen.getByTitle("Topological fields — Vorfeld, Klammern, Mittelfeld, Nachfeld");

  it("toggles the fields on a plain F", async () => {
    mount();
    await screen.findAllByText("erste");
    const before = fieldsToggle().getAttribute("aria-pressed");
    fireEvent.keyDown(window, { key: "f" });
    expect(fieldsToggle().getAttribute("aria-pressed")).not.toBe(before);
  });

  it("leaves ⌘F and ⌃F to the browser", async () => {
    mount();
    await screen.findAllByText("erste");
    const before = fieldsToggle().getAttribute("aria-pressed");
    // `fireEvent` returns false when the handler called preventDefault.
    expect(fireEvent.keyDown(window, { key: "f", metaKey: true })).toBe(true);
    expect(fireEvent.keyDown(window, { key: "f", ctrlKey: true })).toBe(true);
    expect(fieldsToggle().getAttribute("aria-pressed")).toBe(before);
  });

  it("does not take letters typed into a field", async () => {
    mount();
    await screen.findAllByText("erste");
    const before = fieldsToggle().getAttribute("aria-pressed");
    const input = document.createElement("input");
    document.body.append(input);
    try {
      expect(fireEvent.keyDown(input, { key: "f" })).toBe(true);
      expect(fieldsToggle().getAttribute("aria-pressed")).toBe(before);
    } finally {
      input.remove();
    }
  });
});

describe("<SyntaxOverlay /> reattach and Escape keys (#885)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  function mountPair() {
    const onClose = vi.fn();
    render(() => <SyntaxOverlay chunkId="pair" onClose={onClose} />);
    return onClose;
  }
  const reattaching = () =>
    document.querySelector(".syn-hint")?.textContent.includes("Reattaching");

  it("R lifts the focused token, the arrows aim it and Enter commits", async () => {
    mountPair();
    await screen.findAllByText("Gott");
    fireEvent.keyDown(window, { key: "ArrowRight" }); // focus Gott
    fireEvent.keyDown(window, { key: "r" });
    expect(reattaching()).toBe(true);
    // Aimed at its current head (lebt): → hier, ← back to lebt, then ↓, which
    // aims forward like → while a token is lifted, lands on hier again.
    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    fireEvent.keyDown(window, { key: "ArrowDown" });
    fireEvent.keyDown(window, { key: "Enter" });

    const { postCorrection } = await import("~/api/syntaxApi");
    await vi.waitFor(() => {
      expect(postCorrection).toHaveBeenCalledWith("pair", {
        sentOrd: 0,
        tokId: 1,
        kind: "head",
        toVal: "3",
      });
    });
  });

  it("⌥R aims at the root, and says why the root is taken", async () => {
    mountPair();
    await screen.findAllByText("Gott");
    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "r" });
    fireEvent.keyDown(window, { key: "r", altKey: true });
    await vi.waitFor(() => {
      expect(document.body.textContent).toContain("is already the root of this sentence");
    });
    const { postCorrection } = await import("~/api/syntaxApi");
    expect(postCorrection).not.toHaveBeenCalled();
  });

  it("Escape backs out one layer at a time: the lift first, then the overlay", async () => {
    const onClose = mountPair();
    await screen.findAllByText("Gott");
    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "r" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(reattaching()).toBe(false);
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("leaves L, R and P to the browser when no token is focused", async () => {
    mountPair();
    await screen.findAllByText("Gott");
    for (const key of ["l", "r", "p"]) {
      expect(fireEvent.keyDown(window, { key })).toBe(true);
    }
    expect(reattaching()).toBe(false);
  });
});
