// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { CHART } from "../consts";
import {
  between, chartX, chartY, curvePath, dropAt, placeAdded, pointerAt, pushRanks, stepAt, stepY, tempAt, valueAt, yTicks,
} from "./curve";

describe("coordinates", () => {
  it("spans 30-100 °C across the plot, clamping beyond", () => {
    expect(chartX(30)).toBe(CHART.pad.l);
    expect(chartX(100)).toBe(CHART.width - CHART.pad.r);
    expect(chartX(0)).toBe(chartX(30));          // an off band sits at the left edge
    expect(chartX(120)).toBe(chartX(100));
  });

  it("puts 0 at the bottom and 100 at the top", () => {
    expect(chartY(0)).toBe(CHART.height - CHART.pad.b);
    expect(chartY(100)).toBe(CHART.pad.t);
  });

  it("maps back from the chart", () => {
    expect(tempAt(chartX(65))).toBeCloseTo(65);
    expect(valueAt(chartY(40))).toBeCloseTo(40);
  });

  it("reads a pointer in whole degrees, scaled to the box drawn", () => {
    const rect = { left: 100, top: 50, width: CHART.width * 2, height: CHART.height * 2 };
    const at = pointerAt({ rect, x: 100 + chartX(57.4) * 2, y: 50 + chartY(80) * 2 });
    expect(at.t).toBe(57);
    expect(at.y).toBeCloseTo(80);
  });
});

describe("steps", () => {
  it("spreads named levels evenly over 0-100", () => {
    expect([0, 1, 2, 3].map((k) => stepY(k, 4))).toEqual([0, 100 / 3, 200 / 3, 100]);
    expect(stepY(0, 1)).toBe(50);
  });

  it("finds the nearest step, clamped", () => {
    expect(stepAt(40, 4)).toBe(1);
    expect(stepAt(-20, 4)).toBe(0);
    expect(stepAt(140, 4)).toBe(3);
  });

  it("marks the side with the steps, else 0-100", () => {
    expect(yTicks(["Low", "High"])).toEqual([{ y: 0, label: "Low" }, { y: 100, label: "High" }]);
    expect(yTicks(null).map((t) => t.label)).toEqual(["0", "25", "50", "75", "100"]);
  });
});

describe("curvePath", () => {
  const points = [{ t: 40, y: 30 }, { t: 70, y: 60 }];

  it("runs edge to edge through the points", () => {
    const d = curvePath({ points, path: "line" });
    expect(d.startsWith(`M${chartX(30).toFixed(1)},${chartY(30).toFixed(1)}`)).toBe(true);
    expect(d.endsWith(`L${chartX(100).toFixed(1)},${chartY(60).toFixed(1)}`)).toBe(true);
    expect(d.match(/L/g)).toHaveLength(3);
  });

  it("holds each value to the next point as steps", () => {
    const d = curvePath({ points, path: "step" });
    expect(d).toContain(`L${chartX(70).toFixed(1)},${chartY(30).toFixed(1)}L${chartX(70).toFixed(1)},${chartY(60).toFixed(1)}`);
  });

  it("is empty with no points", () => {
    expect(curvePath({ points: [], path: "line" })).toBe("");
  });
});

describe("between", () => {
  const temps = [40, 50, 60];

  it("keeps a whole degree from each neighbour", () => {
    expect(between({ temps, i: 1, t: 75, lo: 30, hi: 100 })).toBe(59);
    expect(between({ temps, i: 1, t: 20, lo: 30, hi: 100 })).toBe(41);
    expect(between({ temps, i: 1, t: 54.6, lo: 30, hi: 100 })).toBe(55);
  });

  it("keeps the ends within the range", () => {
    expect(between({ temps, i: 0, t: 10, lo: 30, hi: 100 })).toBe(30);
    expect(between({ temps, i: 2, t: 130, lo: 30, hi: 95 })).toBe(95);
  });
});

describe("pushRanks", () => {
  it("pushes the neighbours out of the way", () => {
    expect(pushRanks({ ranks: [30, 40, 50, 60], i: 1, v: 55 })).toEqual([30, 55, 55, 60]);
    expect(pushRanks({ ranks: [30, 40, 50, 60], i: 2, v: 25 })).toEqual([25, 25, 25, 60]);
  });

  it("leaves a curve that already rises alone", () => {
    expect(pushRanks({ ranks: [30, 40, 50], i: 1, v: 45 })).toEqual([30, 45, 50]);
  });
});

describe("placeAdded", () => {
  const curve = { temps: [40, 60], ranks: [30, 70], lo: 30, hi: 100, max: 4 };

  it("goes between its neighbours, at a value they allow", () => {
    expect(placeAdded({ ...curve, t: 50, v: 90 })).toEqual({ i: 1, v: 70 });
    expect(placeAdded({ ...curve, t: 50, v: 10 })).toEqual({ i: 1, v: 30 });
    expect(placeAdded({ ...curve, t: 50, v: 45 })).toEqual({ i: 1, v: 45 });
    expect(placeAdded({ ...curve, t: 35, v: 50 })).toEqual({ i: 0, v: 30 });
    expect(placeAdded({ ...curve, t: 80, v: 50 })).toEqual({ i: 2, v: 70 });
  });

  it("is refused out of range, on a point, or past the most points", () => {
    expect(placeAdded({ ...curve, t: 20, v: 50 })).toBeNull();
    expect(placeAdded({ ...curve, t: 60, v: 50 })).toBeNull();
    expect(placeAdded({ ...curve, t: 50, v: 50, max: 2 })).toBeNull();
  });
});

describe("dropAt", () => {
  it("takes a point away, but never the last ones", () => {
    expect(dropAt([1, 2, 3], { i: 1, min: 1 })).toEqual([1, 3]);
    expect(dropAt([1], { i: 0, min: 1 })).toEqual([1]);
  });
});
