// @vitest-environment node
import { describe, expect, it } from "vitest";
import { formatMs, formatMsText, formatPct, utcStamp } from "~/Metrics/format";

// #889: the same latency read "9800ms" in Routes and "9.80s" in Requests,
// because each view rounded its own. One formatter now, the Requests style.

describe("formatMs", () => {
  it.each([
    [0.4, "0.4", "ms"],
    [812, "812", "ms"],
    [999.4, "999", "ms"],
    [9800, "9.80", "s"],
    [12_345, "12.3", "s"],
  ])("formats %s as %s %s", (v, value, unit) => {
    expect(formatMs(v)).toEqual({ value, unit });
  });

  it("takes the unit and precision from a scale, so an axis reads in one unit", () => {
    expect(formatMs(500, 2000)).toEqual({ value: "0.50", unit: "s" });
    expect(formatMs(0, 2000)).toEqual({ value: "0.00", unit: "s" });
    expect(formatMs(250, 800)).toEqual({ value: "250", unit: "ms" });
  });

  it("joins value and unit for running text", () => {
    expect(formatMsText(9800)).toBe("9.80s");
    expect(formatMsText(0.4)).toBe("0.4ms");
  });
});

describe("formatPct", () => {
  it("renders a ratio as a one-decimal percentage", () => {
    expect(formatPct(0.191)).toBe("19.1");
    expect(formatPct(0)).toBe("0.0");
  });
});

describe("utcStamp", () => {
  // 2023-11-14T22:13:20Z
  const T = 1_700_000_000;
  it("is HH:MM in UTC by default", () => {
    expect(utcStamp(T)).toBe("22:13");
  });
  it("adds seconds and the date on request", () => {
    expect(utcStamp(T, { seconds: true })).toBe("22:13:20");
    expect(utcStamp(T, { date: true, seconds: true })).toBe("11-14 22:13:20");
  });
});
