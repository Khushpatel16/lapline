import { describe, expect, it } from "vitest";
import {
  compoundColor,
  driverColors,
  fmtDelta,
  fmtLapTime,
  fmtRaceTime,
  safeNumber,
} from "./format";

describe("fmtLapTime", () => {
  it("formats minute+second lap times", () => {
    expect(fmtLapTime(91.234)).toBe("1:31.234");
  });

  it("formats sub-minute times", () => {
    expect(fmtLapTime(58.1)).toBe("58.100");
  });

  it("handles nullish / non-finite", () => {
    expect(fmtLapTime(null)).toBe("—");
    expect(fmtLapTime(undefined)).toBe("—");
    expect(fmtLapTime(Number.NaN)).toBe("—");
  });
});

describe("fmtDelta", () => {
  it("prefixes positives with +", () => {
    expect(fmtDelta(1.234)).toBe("+1.234");
  });

  it("keeps negatives signed", () => {
    expect(fmtDelta(-0.456)).toBe("-0.456");
  });
});

describe("fmtRaceTime", () => {
  it("formats hour races", () => {
    expect(fmtRaceTime(5025.6)).toBe("1h 23m 45.6s");
  });

  it("formats sub-hour races", () => {
    expect(fmtRaceTime(125.2)).toBe("2m 5.2s");
  });
});

describe("compoundColor", () => {
  it("maps known compounds", () => {
    expect(compoundColor("SOFT")).toBe("#e10600");
    expect(compoundColor("medium")).toBe("#f5c400");
  });

  it("falls back for unknown", () => {
    expect(compoundColor("MYSTERY")).toBe("#9aa7b8");
    expect(compoundColor(null)).toBe("#9aa7b8");
  });
});

describe("driverColors", () => {
  it("preserves team colours when distinct", () => {
    expect(driverColors("#111111", "#222222")).toEqual(["#111111", "#222222"]);
  });

  it("forces contrast for same-team pairings", () => {
    const [, b] = driverColors("#3671C6", "#3671C6");
    expect(b.toLowerCase()).not.toBe("#3671c6");
  });
});

describe("safeNumber", () => {
  it("accepts finite numbers only", () => {
    expect(safeNumber(12)).toBe(12);
    expect(safeNumber("12")).toBeNull();
    expect(safeNumber(null)).toBeNull();
  });
});
