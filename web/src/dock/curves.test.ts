// SPDX-License-Identifier: MIT
import type { Dock, FanCurve, PumpCurve } from "$client";
import { describe, expect, it } from "vitest";
import { stepY } from "../lib/edit/curve";
import {
  addPoint, curveSpec, dropPoint, hotOf, movePoint, pumpBlock, pumpCautions, pumpName, stepNames, type CurveBounds,
} from "./curves";

const MODES = ["off", "low", "medium", "high", "max"];
const LIMITS = { temp_min_c: 30, temp_max_c: 100, max_points: 4, hysteresis_max_c: 15, pump_off_max_c: 75 };
const BOUNDS: CurveBounds = { limits: LIMITS, range: { min: 10, max: 100 }, modes: MODES };

const fan = (...pts: [number, number][]): FanCurve =>
  ({ points: pts.map(([temp_c, duty]) => ({ temp_c, duty })), hysteresis_c: 3 });
const pump = (...pts: [number, string][]): PumpCurve =>
  ({ points: pts.map(([temp_c, mode]) => ({ temp_c, mode })), hysteresis_c: 3 });

const FAN = fan([30, 20], [50, 40], [70, 60]);
const PUMP = pump([30, "low"], [60, "medium"], [80, "high"]);
const curves = { fan: FAN, pump: PUMP };

describe("moving a point", () => {
  it("keeps the fan's temperature between its neighbours, a whole degree apart", () => {
    expect(movePoint({ curves, dev: "fan", i: 1, at: { t: 90, y: 40 }, bounds: BOUNDS }).fan?.points[1]?.temp_c).toBe(69);
    expect(movePoint({ curves, dev: "fan", i: 0, at: { t: 10, y: 20 }, bounds: BOUNDS }).fan?.points[0]?.temp_c).toBe(30);
  });

  it("pushes the fan's neighbours out of the way, within its duty range", () => {
    const up = movePoint({ curves, dev: "fan", i: 0, at: { t: 30, y: 55.4 }, bounds: BOUNDS }).fan;
    expect(up?.points.map((p) => p.duty)).toEqual([55, 55, 60]);
    const down = movePoint({ curves, dev: "fan", i: 2, at: { t: 70, y: 2 }, bounds: BOUNDS }).fan;
    expect(down?.points.map((p) => p.duty)).toEqual([10, 10, 10]);
  });

  it("moves the pump by named steps, pushing its neighbours", () => {
    const moved = movePoint({ curves, dev: "pump", i: 0, at: { t: 30, y: stepY(3, 5) + 4 }, bounds: BOUNDS }).pump;
    expect(moved?.points.map((p) => p.mode)).toEqual(["high", "high", "high"]);
    expect(moved?.hysteresis_c).toBe(3);
  });

  it("leaves the system's curve alone", () => {
    const sys = { fan: null, pump: PUMP };
    expect(movePoint({ curves: sys, dev: "fan", i: 0, at: { t: 40, y: 50 }, bounds: BOUNDS })).toBe(sys);
  });
});

describe("adding and taking away points", () => {
  it("adds a point where it was put, with the value its neighbours allow", () => {
    const added = addPoint({ curves, dev: "fan", at: { t: 40, y: 90 }, bounds: BOUNDS })?.fan;
    expect(added?.points).toEqual([
      { temp_c: 30, duty: 20 }, { temp_c: 40, duty: 40 }, { temp_c: 50, duty: 40 }, { temp_c: 70, duty: 60 },
    ]);
    const step = addPoint({ curves, dev: "pump", at: { t: 90, y: 0 }, bounds: BOUNDS })?.pump;
    expect(step?.points[3]).toEqual({ temp_c: 90, mode: "high" });
  });

  it("refuses outside the limits, on a temperature taken, and past max_points", () => {
    expect(addPoint({ curves, dev: "fan", at: { t: 29, y: 50 }, bounds: BOUNDS })).toBeNull();
    expect(addPoint({ curves, dev: "fan", at: { t: 101, y: 50 }, bounds: BOUNDS })).toBeNull();
    expect(addPoint({ curves, dev: "fan", at: { t: 50, y: 50 }, bounds: BOUNDS })).toBeNull();
    const full = { fan: fan([30, 20], [40, 30], [50, 40], [70, 60]), pump: PUMP };
    expect(addPoint({ curves: full, dev: "fan", at: { t: 80, y: 80 }, bounds: BOUNDS })).toBeNull();
  });

  it("takes a point away, never the last", () => {
    expect(dropPoint({ curves, dev: "pump", i: 1 }).pump?.points.map((p) => p.mode)).toEqual(["low", "high"]);
    const one = { fan: fan([40, 50]), pump: null };
    expect(dropPoint({ curves: one, dev: "fan", i: 0 }).fan?.points).toHaveLength(1);
  });
});

describe("the pump's rules", () => {
  it("warns once for each step with a caution the curve reaches", () => {
    const caution = { max: "spare it", high: "loud" };
    expect(pumpCautions(pump([30, "low"], [70, "high"], [80, "max"], [90, "high"]), caution))
      .toEqual(["⚠ loud", "⚠ spare it"]);
    expect(pumpCautions(PUMP, null)).toEqual([]);
  });

  it("refuses a curve that ends on the stop step", () => {
    const why = pumpBlock({ curve: pump([30, "low"], [60, "off"]), off: "off", limits: LIMITS });
    expect(why).toBe("⛔ The curve ends on Off: the pump would stay stopped however hot it gets.");
  });

  it("refuses a stopped pump started again above pump_off_max_c (75 °C), not at it", () => {
    expect(pumpBlock({ curve: pump([30, "off"], [76, "low"]), off: "off", limits: LIMITS })).toContain("⛔ Off up to 76 °C");
    expect(pumpBlock({ curve: pump([30, "off"], [75, "low"]), off: "off", limits: LIMITS })).toBe("");
  });

  it("has nothing to say of a curve that never stops it, or a dock without a stop step", () => {
    expect(pumpBlock({ curve: PUMP, off: "off", limits: LIMITS })).toBe("");
    expect(pumpBlock({ curve: pump([30, "off"], [90, "low"]), off: null, limits: LIMITS })).toBe("");
  });
});

describe("the charts", () => {
  const status = { ok: true, running: true, fan: 40, pump: "medium", pump_volts: { medium: 7.5 } } as Dock;
  const tel = { sensors: { cpu_temp_c: 61, gpu_temp_c: 55 } };

  it("draws the fan as a line of duties, the ring where the dock is", () => {
    const spec = curveSpec({ curves, dev: "fan", status, tel, modes: MODES, readonly: false, live: true });
    expect(spec.path).toBe("line");
    expect(spec.points[1]).toEqual({ t: 50, y: 40, tip: "50°C → 40%" });
    expect(spec.live).toEqual({ t: 61, y: 40 });
  });

  it("draws the pump as named steps held to the next point", () => {
    const spec = curveSpec({ curves, dev: "pump", status, tel, modes: MODES, readonly: true, live: true });
    expect(spec.path).toBe("step");
    expect(spec.steps).toEqual(stepNames(MODES));
    expect(spec.points[1]).toEqual({ t: 60, y: stepY(2, 5), tip: "60°C → Medium · 7.5 V" });
    expect(spec.readonly).toBe(true);
    expect(spec.live).toEqual({ t: 61, y: stepY(2, 5) });
  });

  it("has no ring off the profile in force, or before the dock is sent anything", () => {
    expect(curveSpec({ curves, dev: "fan", status, tel, modes: MODES, readonly: false, live: false }).live).toBeNull();
    const silent = { ok: true, running: true } as Dock;
    expect(curveSpec({ curves, dev: "fan", status: silent, tel, modes: MODES, readonly: false, live: true }).live).toBeNull();
  });

  it("names a step with its voltage where it's known", () => {
    expect(pumpName(status, "medium")).toBe("Medium · 7.5 V");
    expect(pumpName(status, "low")).toBe("Low");
  });

  it("follows the hotter of the CPU and GPU", () => {
    expect(hotOf({ sensors: { cpu_temp_c: 50, gpu_temp_c: 72 } })).toBe(72);
    expect(hotOf({})).toBeNull();
  });
});
