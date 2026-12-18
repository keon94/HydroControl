// SPDX-License-Identifier: MIT
/**
 * The curve chart's maths: one chart for every curve the page edits.
 * Temperature across, 30-100 °C in whole degrees; up the side a percentage,
 * or a pump's named steps spread over the same 0-100. A point drags both
 * ways, kept between its neighbours, and a value moved pushes the others out
 * of its way, so the curve on screen is always one the far end takes.
 *
 * The machine's fans work in DUTY PERCENT, not rpm. Duty is what's
 * commanded; rpm is a measurement that drifts with dust, altitude and fan
 * age, so an rpm axis would promise a setpoint nothing can hold. Measured
 * rpm is shown read-only beside the chart instead.
 *
 * A value is a "rank" here: a duty, or a step's index. Both only ever rise
 * with the temperature.
 */
import { CHART, CURVE_T_MAX, CURVE_T_MIN, CURVE_Y_TICKS } from "../consts";
import type { CurvePoint } from "../models";

const PLOT_W = CHART.width - CHART.pad.l - CHART.pad.r;
const PLOT_H = CHART.height - CHART.pad.t - CHART.pad.b;

/** `v`, kept within `lo`..`hi`. */
export function clamp(v: number, range: { lo: number; hi: number }): number {
  return Math.max(range.lo, Math.min(range.hi, v));
}

/** The chart's x for `t` °C. A point below 30 °C (an off band from 0 °C) sits at the left edge. */
export function chartX(t: number): number {
  const c = clamp(t, { lo: CURVE_T_MIN, hi: CURVE_T_MAX });
  return CHART.pad.l + ((c - CURVE_T_MIN) / (CURVE_T_MAX - CURVE_T_MIN)) * PLOT_W;
}

/** The chart's y for a value of 0-100. */
export function chartY(y: number): number {
  return CHART.height - CHART.pad.b - (y / 100) * PLOT_H;
}

/** The temperature at the chart's x `px` (not rounded, not clamped). */
export function tempAt(px: number): number {
  return CURVE_T_MIN + ((px - CHART.pad.l) / PLOT_W) * (CURVE_T_MAX - CURVE_T_MIN);
}

/** The value (0-100) at the chart's y `py` (not clamped). */
export function valueAt(py: number): number {
  return ((CHART.height - CHART.pad.b - py) / PLOT_H) * 100;
}

/**
 * Where a pointer is on a chart drawn into `rect`, in whole degrees and the
 * chart's 0-100: the viewBox is scaled to the box it's drawn in.
 */
export function pointerAt(args: {
  rect: { left: number; top: number; width: number; height: number }; x: number; y: number;
}): CurvePoint {
  const { rect } = args;
  const px = ((args.x - rect.left) / rect.width) * CHART.width;
  const py = ((args.y - rect.top) / rect.height) * CHART.height;
  return { t: Math.round(tempAt(px)), y: valueAt(py) };
}

/** Step `k` of `n` on the chart's 0-100: evenly spread, the one of one in the middle. */
export function stepY(k: number, n: number): number {
  return n > 1 ? (k * 100) / (n - 1) : 50;
}

/** The step of `n` nearest the chart's value `y`. */
export function stepAt(y: number, n: number): number {
  return clamp(Math.round((y / 100) * (n - 1)), { lo: 0, hi: Math.max(0, n - 1) });
}

/** The marks up a chart's side: its named steps, else 0-100. */
export function yTicks(steps: readonly string[] | null | undefined): { y: number; label: string }[] {
  if (steps) return steps.map((label, k) => ({ y: stepY(k, steps.length), label }));
  return CURVE_Y_TICKS.map((y) => ({ y, label: String(y) }));
}

/**
 * The curve's path, from the left edge to the right: straight between its
 * points (`line`), or each value held until the next point (`step`).
 */
export function curvePath(args: { points: readonly CurvePoint[]; path: "line" | "step" }): string {
  const p = args.points;
  const first = p[0];
  const last = p[p.length - 1];
  if (!first || !last) return "";
  const at = (t: number, y: number): string => `${chartX(t).toFixed(1)},${chartY(y).toFixed(1)}`;
  let d = `M${at(CURVE_T_MIN, first.y)}`;
  p.forEach((q, i) => {
    const before = p[i - 1];
    if (args.path === "step" && before) d += `L${at(q.t, before.y)}`;
    d += `L${at(q.t, q.y)}`;
  });
  return `${d}L${at(CURVE_T_MAX, last.y)}`;
}

/**
 * Temperature `t` for point `i` of `temps`, between its neighbours: a whole
 * degree above the one before and below the next, and within `lo`..`hi`.
 */
export function between(args: { temps: readonly number[]; i: number; t: number; lo: number; hi: number }): number {
  const { temps, i } = args;
  const before = temps[i - 1];
  const after = temps[i + 1];
  const lo = before === undefined ? args.lo : Math.max(args.lo, before + 1);
  const hi = after === undefined ? args.hi : Math.min(args.hi, after - 1);
  return clamp(Math.round(args.t), { lo, hi });
}

/**
 * `ranks` with point `i` at `v`, and the others pushed out of its way: none
 * before it above it, none after it below it. Never falling as the
 * temperature rises, by construction rather than by refusal.
 */
export function pushRanks(args: { ranks: readonly number[]; i: number; v: number }): number[] {
  return args.ranks.map((r, j) => (j < args.i ? Math.min(r, args.v) : j > args.i ? Math.max(r, args.v) : args.v));
}

/**
 * Where a point double-clicked in at `t` goes, and the value its neighbours
 * allow nearest `v`; null where none can: outside `lo`..`hi`, on a
 * temperature taken, or with `max` points already.
 */
export function placeAdded(args: {
  temps: readonly number[]; ranks: readonly number[]; t: number; v: number; lo: number; hi: number; max: number;
}): { i: number; v: number } | null {
  const { temps, ranks, t } = args;
  if (temps.length >= args.max || t < args.lo || t > args.hi || temps.includes(t)) return null;
  const found = temps.findIndex((x) => x > t);
  const i = found < 0 ? temps.length : found;
  const lo = ranks[i - 1] ?? -Infinity;
  const hi = ranks[i] ?? Infinity;
  return { i, v: clamp(args.v, { lo, hi }) };
}

/** `list` without item `i`, unless that would leave fewer than `min`. */
export function dropAt<T>(list: readonly T[], at: { i: number; min: number }): T[] {
  return list.length > at.min ? list.filter((_, j) => j !== at.i) : [...list];
}
