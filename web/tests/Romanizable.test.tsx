import { describe, expect, it } from "vitest";
import { render, screen } from "@solidjs/testing-library";
import { Romanizable } from "~/Concordance/components/Romanizable";

describe("<Romanizable />", () => {
  it("wraps a Greek word in a hover tooltip carrying its romanization", () => {
    const { container } = render(() => <Romanizable text="λόγος" />);
    // The Greek word itself is still shown as the trigger.
    expect(screen.getByText("λόγος")).toBeInTheDocument();
    // …inside a HoverTip whose tooltip body is the Latin transliteration.
    const wrap = container.querySelector(".hovertip-wrap");
    expect(wrap).not.toBeNull();
    expect(container.querySelector(".hovertip-text")?.textContent).toBe("logos");
  });

  it("romanizes rough breathing and proper-noun capitalization", () => {
    const { container } = render(() => <Romanizable text="Ἀθηνᾶ" />);
    expect(container.querySelector(".hovertip-text")?.textContent).toBe("Athena");
  });

  // #900: only Greek was dispatched here, though the Reader romanizes all three.
  it.each([
    ["Hebrew", "שָׁלוֹם", "shalom"],
    ["Arabic", "كِتَابٌ", "kitabun"],
  ])("romanizes a %s word too", (_script, word, latin) => {
    const { container } = render(() => <Romanizable text={word} />);
    expect(container.querySelector(".hovertip-text")?.textContent).toBe(latin);
  });

  it("romanizes each word of a phrase by its own initial rules", () => {
    const { container } = render(() => <Romanizable text="περὶ ῥητορικῆς" />);
    expect(container.querySelector(".hovertip-text")?.textContent).toBe("peri rhetorikes");
  });

  it("shows no tooltip when the romanization is empty", () => {
    // A lone hamza carries no Latin letter in the pragmatic scheme.
    const { container } = render(() => <Romanizable text="ء" />);
    expect(screen.getByText("ء")).toBeInTheDocument();
    expect(container.querySelector(".hovertip-wrap")).toBeNull();
  });

  it("renders Latin-script text untouched — no tooltip wrapper", () => {
    const { container } = render(() => <Romanizable text="Geist" />);
    expect(screen.getByText("Geist")).toBeInTheDocument();
    expect(container.querySelector(".hovertip-wrap")).toBeNull();
  });
});
