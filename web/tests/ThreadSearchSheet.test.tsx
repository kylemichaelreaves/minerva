import { render } from "@solidjs/testing-library";
import { describe, expect, it, vi } from "vitest";
import { ThreadSearchSheet } from "~/Thread/components/ThreadSearchSheet";
import type { Turn } from "~/utils/types";
import { must } from "./helpers/must";
import { fireEvent } from "./helpers/settledFireEvent";

const MESSAGES: Turn[] = [
  { role: "user", text: "What is the cave?", time: "11:41" },
  { role: "user", text: "And the divided line, after the cave?", time: "11:42" },
];

describe("<ThreadSearchSheet />", () => {
  it.each([
    ["", "Type to search"],
    ["divided", "1 match"],
    ["cave", "2 matches"],
    ["Hegel", "0 matches"],
  ])("searching for %j reports %j", (query, count) => {
    render(() => <ThreadSearchSheet open={true} messages={MESSAGES} onClose={vi.fn()} />);
    const input = must(document.querySelector<HTMLInputElement>(".thread-search-input"));
    if (query) fireEvent.input(input, { target: { value: query } });
    expect(document.querySelector(".thread-search-count")?.textContent.trim()).toBe(count);
  });
});
