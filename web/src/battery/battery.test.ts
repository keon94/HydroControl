// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { Telemetry } from "$client";
import { fillPercent } from "../lib/controls/range";
import {
  awakeFor, chargeChoice, described, fabricationText, figure, LIGHTING_MODES, powerText, ratioOff, rtxWhy,
  SAVER_MODES, VOLTS, voltsNote, voltsPosition,
} from "./battery";

describe("described", () => {
  it("finds the choice, else falls back to the first", () => {
    expect(described(SAVER_MODES, "on").id).toBe("on");
    expect(described(LIGHTING_MODES, "nope").id).toBe("keep");
    expect(described(LIGHTING_MODES, null).id).toBe("keep");
  });
});

describe("powerText", () => {
  it("says where power comes from, or that it isn't known", () => {
    expect(powerText(true)).toBe("on battery");
    expect(powerText(false)).toBe("on AC");
    expect(powerText(null)).toBe("power unknown");
  });
});

describe("awakeFor", () => {
  it("counts minutes up to an hour and a half, hours after", () => {
    expect(awakeFor(600)).toBe("10 min");
    expect(awakeFor(5399)).toBe("90 min");
    expect(awakeFor(7200)).toBe("2 h");
  });
});

describe("rtxWhy", () => {
  it("blames the driver first: nothing else matters when it can't sleep", () => {
    expect(rtxWhy({ present: true, runtime_d3: false, displays: ["HDMI-A-1"] })).toMatch(/^It can't sleep at all/);
  });

  it("names the displays wired to it, then what holds it open", () => {
    expect(rtxWhy({ present: true, displays: ["HDMI-A-1"], holders: ["steam"] }))
      .toBe("HDMI-A-1 is wired to the RTX: it stays awake while a display is lit there. Open on it: steam.");
    expect(rtxWhy({ present: true, displays: ["DP-1", "DP-2"] })).toMatch(/^DP-1, DP-2 are wired/);
    expect(rtxWhy({ present: true })).toBe("Open on it: nothing found.");
  });
});

describe("voltsPosition", () => {
  it("spans the cutoff to the rating, kept to the track", () => {
    expect(voltsPosition(VOLTS.min)).toBe(0);
    expect(voltsPosition(VOLTS.rated)).toBe(100);
    expect(voltsPosition(2.5)).toBe(0);
    expect(voltsPosition(5)).toBe(100);
    expect(voltsPosition(VOLTS.ceiling)).toBeCloseTo(81.03, 2);
  });
});

describe("voltsNote", () => {
  const tel = (over: Partial<Telemetry>): Telemetry => ({ volts_per_cell: 4.0, ...over });

  it("says a load pulls it low and a charge pushes it high", () => {
    expect(voltsNote(tel({ current_ma: 1200, status: "Discharging" }))).toMatch(/^Under a 1200 mA load/);
    expect(voltsNote(tel({ current_ma: 800, status: "Charging" }))).toMatch(/^Charging at 800 mA/);
  });

  it("calls it the resting voltage with no current, and says nothing without a reading", () => {
    expect(voltsNote(tel({ current_ma: 0, status: "Not charging" }))).toMatch(/^At rest/);
    expect(voltsNote({})).toBe("");
  });
});

describe("fabricationText", () => {
  it("speaks only while the OS reports charge that isn't moving", () => {
    expect(fabricationText({ fabricating: false })).toBeNull();
    expect(fabricationText({ fabricating: true, coulomb_claimed_mah: 140, coulomb_measured_mah: 3 }))
      .toMatch(/climbed 140 mAh since this leg began while 3 mAh actually moved/);
  });
});

describe("ratioOff", () => {
  it("flags measured and reported charge more than 15% apart", () => {
    expect(ratioOff(1.0)).toBe(false);
    expect(ratioOff(0.9)).toBe(false);
    expect(ratioOff(0.8)).toBe(true);
    expect(ratioOff(1.2)).toBe(true);
    expect(ratioOff(null)).toBe(false);
  });
});

describe("figure", () => {
  it("keeps whole numbers, rounds the rest, and dashes what's missing", () => {
    expect(figure(4200)).toBe("4200");
    expect(figure(12.345)).toBe("12.3");
    expect(figure(3.98765, 3)).toBe("3.988");
    expect(figure(null)).toBe("—");
  });
});

describe("chargeChoice", () => {
  it("names the limit where it's known", () => {
    expect(chargeChoice({ id: "stationary", label: "Stationary", limit_pct: 60 }).name).toBe("Stationary · 60 %");
    expect(chargeChoice({ id: "full", label: "Full" }).name).toBe("Full");
  });
});

describe("fillPercent", () => {
  it("fills the track to the value, kept in bounds", () => {
    expect(fillPercent({ value: 60, min: 20, max: 100 })).toBe(50);
    expect(fillPercent({ value: 10, min: 20, max: 100 })).toBe(0);
    expect(fillPercent({ value: 5, min: 5, max: 5 })).toBe(0);
  });
});
