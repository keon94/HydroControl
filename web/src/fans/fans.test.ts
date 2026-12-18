// SPDX-License-Identifier: MIT
import type { FanPoint, Fans, PresetInfo, PresetListing } from "$client";
import { describe, expect, it } from "vitest";
import {
  backTo, barState, controlText, curvesToAdd, draftOf, dutyOf, FAN_CARDS, FAN_SYSTEM, fanSpec, hysteresisOf, inForce,
  moveFanPoint, profileChoices, profileLabel, selected, shown, systemIn, withHysteresis, type FanView,
} from "./fans";

/** A point from [up_c, down_c, duty]. */
const pt = (...[up_c, down_c, duty]: [number, number, number]): FanPoint => ({ up_c, down_c, duty });
const CURVE = [pt(0, 0, 30), pt(40, 37, 30), pt(60, 57, 50), pt(80, 77, 80)];
const curves = { cpu: CURVE, gpu: CURVE };

const FAN: Fans = {
  supported: true, system: false, fans: ["cpu", "gpu"], presets: {}, note: "", min_duty: 25, max_temp_c: 95,
  active_profile: "Mine",
  cooling: { now: "air", kinds: [{ id: "air", name: "Air" }, { id: "water", name: "Water" }] },
  by_cooling: {
    air: [{ name: "quiet", builtin: true, curves }, { name: "Mine", builtin: false, curves }],
    water: [{ name: "quiet", builtin: true, curves }, { name: "Wet", builtin: false, curves }],
  },
};

function preset(fan: Record<string, string | null>): PresetInfo {
  const cooling = Object.fromEntries(Object.entries(fan).map(([c, p]) => [c, { fan_profile: p, desc: "" }]));
  return { id: "p", name: "P", label: "P", icon: "", desc: "", active: true, builtin: false, base: "b", cooling };
}

function presets(p: PresetInfo): PresetListing {
  return { applied: p.id, presets: [p] } as unknown as PresetListing;
}

function view(over: Partial<FanView> = {}): FanView {
  return { fan: FAN, presets: presets(preset({ air: "Mine", water: "Wet" })), picked: null, cool: null, draft: null, ...over };
}

describe("what's in force", () => {
  it("is the fans' own profile in the cooling in force", () => {
    expect(inForce(view(), "air")).toBe("Mine");
    expect(inForce(view({ fan: { ...FAN, system: true } }), "air")).toBeNull();
  });

  it("is the preset's choice in another cooling", () => {
    expect(inForce(view(), "water")).toBe("Wet");
    expect(systemIn(view(), "water")).toBe(false);
    expect(systemIn(view({ presets: presets(preset({ air: "Mine", water: null })) }), "water")).toBe(true);
  });
});

describe("the profile shown", () => {
  it("is the one in force until another is picked", () => {
    expect(selected(view())).toBe("Mine");
    expect(selected(view({ picked: "quiet" }))).toBe("quiet");
    expect(selected(view({ picked: "gone" }))).toBe("Mine");
    expect(selected(view({ cool: "water" }))).toBe("Wet");
  });

  it("is System, read-only and with no curve, when the fans are the system's", () => {
    const v = view({ fan: { ...FAN, system: true } });
    expect(selected(v)).toBe(FAN_SYSTEM);
    expect(shown(v)).toMatchObject({ system: true, curves: {} });
    const spec = fanSpec({ v, card: FAN_CARDS[0] as never, tel: {} });
    expect(spec).toMatchObject({ readonly: true, floor: 0, points: [] });
  });

  it("is the draft, while it's of the one picked in the cooling shown", () => {
    const draft = { name: "Mine", cooling: "air", curves: { cpu: [pt(50, 47, 60)] } };
    expect(shown(view({ draft }))).toMatchObject({ draft: true, curves: draft.curves });
    expect(shown(view({ draft, cool: "water" }))?.draft).toBe(false);
  });

  it("copies what's shown into a draft, so editing it leaves the profile be", () => {
    const v = view();
    const d = draftOf(v, shown(v) as never);
    expect(d.cooling).toBe("air");
    d.curves["cpu"]?.splice(0);
    expect(CURVE).toHaveLength(4);
  });

  it("adds from a draft's curves where there is one", () => {
    const draft = { name: "Mine", cooling: "air", curves: { cpu: [pt(50, 47, 60)] } };
    expect(curvesToAdd(view({ draft }), "Mine")).toBe(draft.curves);
    expect(curvesToAdd(view(), "quiet")).toEqual(curves);
  });
});

describe("moving a point", () => {
  it("keeps duty between the floor and 100, pushing the others out of its way", () => {
    expect(moveFanPoint({ points: CURVE, i: 2, at: { t: 60, y: 90.4 }, fan: FAN }).map((p) => p.duty))
      .toEqual([30, 30, 90, 90]);
    expect(moveFanPoint({ points: CURVE, i: 2, at: { t: 60, y: 5 }, fan: FAN }).map((p) => p.duty))
      .toEqual([25, 25, 25, 80]);
  });

  it("moves across between its neighbours, keeping its hysteresis", () => {
    expect(moveFanPoint({ points: CURVE, i: 2, at: { t: 90, y: 50 }, fan: FAN })[2]).toEqual(pt(79, 76, 50));
    expect(moveFanPoint({ points: CURVE, i: 3, at: { t: 99, y: 80 }, fan: FAN })[3]).toEqual(pt(95, 92, 80));
  });

  it("keeps an off-band point's temperature", () => {
    expect(moveFanPoint({ points: CURVE, i: 0, at: { t: 45, y: 28 }, fan: FAN })[0]).toEqual(pt(0, 0, 28));
  });

  it("leaves the curve it was given alone", () => {
    moveFanPoint({ points: CURVE, i: 1, at: { t: 45, y: 99 }, fan: FAN });
    expect(CURVE[1]).toEqual(pt(40, 37, 30));
  });
});

describe("hysteresis", () => {
  it("is the most common, the smallest of a tie, 3 with none", () => {
    expect(hysteresisOf(CURVE)).toBe(3);
    expect(hysteresisOf([pt(40, 38, 30), pt(50, 45, 40)])).toBe(2);
    expect(hysteresisOf([pt(0, 0, 30)])).toBe(3);
  });

  it("is set on every rising point, never below 0 °C", () => {
    expect(withHysteresis([pt(0, 0, 30), pt(4, 1, 30), pt(60, 57, 50)], 5))
      .toEqual([pt(0, 0, 30), pt(4, 0, 30), pt(60, 55, 50)]);
  });
});

describe("the chart", () => {
  const cpu = FAN_CARDS[0] as never;

  it("draws duty against temperature, the off band fixed, the floor the profile's", () => {
    const spec = fanSpec({ v: view(), card: cpu, tel: {} });
    expect(spec.points.map((p) => [p.t, p.y, !!p.fixed])).toEqual([[0, 30, true], [40, 30, false], [60, 50, false], [80, 80, false]]);
    expect(spec.points[1]?.tip).toBe("40°C → 30%  (falls back below 37°C)");
    expect(spec).toMatchObject({ floor: 25, readonly: false, path: "line" });
  });

  it("is read-only for the machine's own", () => {
    expect(fanSpec({ v: view({ picked: "quiet" }), card: cpu, tel: {} }).readonly).toBe(true);
  });

  it("rings where the machine is, only in the cooling in force", () => {
    const tel = { sensors: { cpu_temp_c: 55, pwm1: 128 } };
    expect(fanSpec({ v: view(), card: cpu, tel }).live).toEqual({ t: 55, y: dutyOf(128) });
    expect(fanSpec({ v: view({ cool: "water" }), card: cpu, tel }).live).toBeNull();
    expect(dutyOf(255)).toBe(100);
    expect(dutyOf(128)).toBe(50);
  });
});

describe("the action bar", () => {
  it("has nothing to undo or save until there's a draft", () => {
    expect(barState(view())).toEqual({ name: "Mine", detail: "Air · in force", undo: "Nothing has changed", save: "Nothing has changed" });
  });

  it("saves a draft of the user's own", () => {
    const draft = { name: "Mine", cooling: "air", curves };
    expect(barState(view({ draft }))).toMatchObject({ detail: "Air · unsaved changes, in force", undo: "", save: "" });
  });

  it("says System has nothing to save", () => {
    const b = barState(view({ picked: FAN_SYSTEM }));
    expect(b.name).toBe("System");
    expect(b.detail).toBe("Air · not in force");
    expect(b.save).toContain("System leaves the fans to the firmware");
  });

  it("says where a profile in another cooling stands", () => {
    expect(barState(view({ cool: "water" })).detail).toBe("Water · the preset's for Water");
  });

  it("says when the fans are being written", () => {
    expect(barState(view({ fan: { ...FAN, busy: "writing" } })).detail).toBe("Air · in force · writing to the fans…");
  });
});

describe("the cards' words", () => {
  it("names what's in force, and the way back to it", () => {
    expect(controlText(view())).toBe("Mine · Air");
    expect(controlText(view({ fan: { ...FAN, system: true } }))).toBe("System · Air");
    expect(backTo(view())).toBeNull();
    expect(backTo(view({ picked: "quiet" }))).toBe("Mine");
  });

  it("lists System first, and marks the one in force", () => {
    expect(profileChoices(view()).map((c) => c.name)).toEqual(["System", "Quiet", "Mine · in force"]);
    expect(profileChoices(view({ cool: "water" })).map((c) => c.name)).toEqual(["System", "Quiet", "Wet · the preset's"]);
    expect(profileLabel({ name: "cool", builtin: true })).toBe("Cool");
  });
});
