// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import {
  canAddTool, FREQ_PAIR, freqWant, ghz, heldText, MAX_TOOLS, overrideNote, POWER_PAIR, powerWant, pushPair, snapFreq,
  snapRange, toolError, toolOptions,
} from "./cpu";
import { CPU_WATTS as WATTS, draft } from "./testdata";

const FREQ = { min_mhz: 1217, max_mhz: 5461 };

describe("frequencies", () => {
  it("snap to 100 MHz, and to the ends within 50 of them", () => {
    expect(snapFreq({ value: 1240, min: 1217, max: 5461 })).toBe(1217);
    expect(snapFreq({ value: 1290, min: 1217, max: 5461 })).toBe(1300);
    expect(snapFreq({ value: 3449, min: 1217, max: 5461 })).toBe(3400);
    expect(snapFreq({ value: 5420, min: 1217, max: 5461 })).toBe(5461);
    expect(snapRange({ min: 1220, max: 4012 }, FREQ)).toEqual({ min: 1217, max: 4000 });
  });

  it("read in GHz, and span the whole range when the preset holds none", () => {
    expect(ghz(5461)).toBe("5.46 GHz");
    expect(freqWant(draft("x"), FREQ)).toEqual({ min: 1217, max: 5461 });
    expect(freqWant(draft("x", { freq: { min: 2000, max: 3000 } }), FREQ)).toEqual({ min: 2000, max: 3000 });
  });
});

describe("a pair of sliders", () => {
  it("pushes the other along rather than cross it", () => {
    expect(pushPair({ values: { min: 2000, max: 3000 }, pair: FREQ_PAIR, id: "min", v: 3500 })).toEqual({ min: 3500, max: 3500 });
    expect(pushPair({ values: { min: 2000, max: 3000 }, pair: FREQ_PAIR, id: "max", v: 1500 })).toEqual({ min: 1500, max: 1500 });
    expect(pushPair({ values: { sustained: 90, short: 120 }, pair: POWER_PAIR, id: "sustained", v: 100 }))
      .toEqual({ sustained: 100, short: 120 });
  });
});

describe("CPU power", () => {
  it("starts at the preset's, else the mode's own, else the top of the range", () => {
    const mode = { sustained: 100, short: 130 };
    expect(powerWant({ vs: draft("x"), spec: WATTS, start: mode })).toEqual(mode);
    expect(powerWant({ vs: draft("x", { cpuPower: { sustained: 60 } }), spec: WATTS, start: {} }))
      .toEqual({ sustained: 60, short: 160 });
  });

  it("says what's in force only where it differs", () => {
    const show = (n: number): string => `${String(n)} W`;
    expect(heldText({ held: 80, want: 90, show })).toBe("in force 80 W");
    expect(heldText({ held: 90, want: 90, show })).toBe("");
    expect(heldText({ held: null, want: 90, show })).toBe("");
  });
});

describe("the override switch", () => {
  it("says who sets the group", () => {
    expect(overrideNote({ on: true, fixed: false })).toMatch(/^Set here/);
    expect(overrideNote({ on: false, fixed: false })).toMatch(/^Left to the system, or to other software/);
    expect(overrideNote({ on: false, fixed: true })).toMatch(/machine's own preset.*Right-click/);
  });
});

describe("tools", () => {
  it("can be added to the user's presets, up to MAX_TOOLS, when one is installed", () => {
    expect(canAddTool({ fixed: false, names: ["LACT"], count: 0 })).toBe(true);
    expect(canAddTool({ fixed: true, names: ["LACT"], count: 0 })).toBe(false);
    expect(canAddTool({ fixed: false, names: [], count: 0 })).toBe(false);
    expect(canAddTool({ fixed: false, names: ["LACT"], count: MAX_TOOLS })).toBe(false);
  });

  it("list one no longer installed as such", () => {
    expect(toolOptions(["LACT"], { name: "gone", args: "" })).toEqual([
      { name: "LACT", label: "LACT" }, { name: "gone", label: "gone (not installed)" },
    ]);
  });

  it("show what one said the last time it failed, with the same arguments", () => {
    const runs = { gpu_tools: [{ name: "LACT", args: "-x ", ok: false, said: "no such flag" }] };
    expect(toolError({ runs, part: "gpu", t: { name: "LACT", args: " -x" } })).toBe("no such flag");
    expect(toolError({ runs, part: "gpu", t: { name: "LACT", args: "-y" } })).toBeNull();
    expect(toolError({ runs, part: "cpu", t: { name: "LACT", args: "-x" } })).toBeNull();
  });
});
