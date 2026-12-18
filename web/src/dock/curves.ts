// SPDX-License-Identifier: MIT
/**
 * The dock's two curves: its fan, a duty % from each point's temperature
 * up, and its pump, a named step (one of the dock's pump modes) from each
 * point up, held until the next. Both follow the hotter of the CPU and GPU.
 *
 * Edits keep a curve one the daemon takes: temperatures within its limits
 * and a whole degree apart, values that never fall as the temperature
 * rises (a value moved pushes its neighbours out of its way), no more
 * points than it allows and never fewer than one. The limits are the
 * daemon's (`Dock.limits`); without them nothing is edited.
 *
 * The pump has two rules of its own, said as the curve is dragged: a step
 * with a caution (config/'s `caution:`) warns, and stays usable; the step
 * that stops the pump is for the cool end only, so a curve that ends on it,
 * or starts it again too late, can't be saved.
 */
import type { CurveLimits, Dock, PumpCurve, Range, Telemetry } from "$client";
import { between, clamp, dropAt, placeAdded, pushRanks, stepAt, stepY } from "../lib/edit/curve";
import { readFigure, type CurvePoint, type CurveSpec, type DockDraft } from "../lib/models";

export type Device = "fan" | "pump";

/** A profile's two curves, each null for the system's. */
export type DockCurves = Pick<DockDraft, "fan" | "pump">;

/** What a dock curve is edited within: the daemon's limits, the fan's duty range, the pump's steps. */
export interface CurveBounds {
  readonly limits: CurveLimits;
  readonly range: Range;
  readonly modes: readonly string[];
}

/** A curve as the edits see it: temperatures, and a rank for each (a duty, or a pump step's index). */
interface Ranked {
  readonly temps: number[];
  readonly ranks: number[];
}

/** `s` with its first letter capitalised: a pump mode as it's named. */
export function capitalise(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** The pump's steps as they're named up the chart's side. */
export function stepNames(modes: readonly string[]): string[] {
  return modes.map(capitalise);
}

/** A pump step's index among the modes; one the dock doesn't list is the lowest. */
function stepIndex(modes: readonly string[], mode: string): number {
  return Math.max(0, modes.indexOf(mode));
}

/** Pump mode `mode` as it's named, with its voltage where that's known. */
export function pumpName(status: Dock | null, mode: string): string {
  const v = status?.pump_volts?.[mode];
  return `${capitalise(mode)}${v === undefined ? "" : ` · ${String(v)} V`}`;
}

/** Curve `dev` of `curves` as temperatures and ranks, or null for the system's. */
function rankedOf(args: { curves: DockCurves; dev: Device; modes: readonly string[] }): Ranked | null {
  if (args.dev === "fan") {
    const c = args.curves.fan;
    return c && { temps: c.points.map((p) => p.temp_c), ranks: c.points.map((p) => p.duty) };
  }
  const c = args.curves.pump;
  return c && { temps: c.points.map((p) => p.temp_c), ranks: c.points.map((p) => stepIndex(args.modes, p.mode)) };
}

/** `curves` with curve `dev` made of `r`, its hysteresis kept. */
function withRanked(args: { curves: DockCurves; dev: Device; r: Ranked; modes: readonly string[] }): DockCurves {
  const { curves, r, modes } = args;
  if (args.dev === "fan") {
    const points = r.temps.map((temp_c, j) => ({ temp_c, duty: r.ranks[j] ?? 0 }));
    return { ...curves, fan: { points, hysteresis_c: curves.fan?.hysteresis_c ?? 0 } };
  }
  const points = r.temps.map((temp_c, j) => ({ temp_c, mode: modes[r.ranks[j] ?? 0] ?? modes[0] ?? "" }));
  return { ...curves, pump: { points, hysteresis_c: curves.pump?.hysteresis_c ?? 0 } };
}

/** The rank at the chart's value `y`: a whole duty within the fan's range, or the nearest pump step. */
function rankAt(args: { dev: Device; y: number; bounds: CurveBounds }): number {
  const { range, modes } = args.bounds;
  return args.dev === "fan" ? clamp(Math.round(args.y), { lo: range.min, hi: range.max }) : stepAt(args.y, modes.length);
}

/** Point `i` of curve `dev` moved to `at`: across between its neighbours, up pushing them out of its way. */
export function movePoint(args: {
  curves: DockCurves; dev: Device; i: number; at: CurvePoint; bounds: CurveBounds;
}): DockCurves {
  const { curves, dev, i, bounds } = args;
  const r = rankedOf({ curves, dev, modes: bounds.modes });
  if (!r || i < 0 || i >= r.temps.length) return curves;
  const { temp_min_c: lo, temp_max_c: hi } = bounds.limits;
  const temps = [...r.temps];
  temps[i] = between({ temps: r.temps, i, t: args.at.t, lo, hi });
  const ranks = pushRanks({ ranks: r.ranks, i, v: rankAt({ dev, y: args.at.y, bounds }) });
  return withRanked({ curves, dev, r: { temps, ranks }, modes: bounds.modes });
}

/**
 * A point added to curve `dev` at `at`, with the value its neighbours allow
 * nearest; null where none can go: outside the limits, on a temperature
 * taken, or with the most points already.
 */
export function addPoint(args: { curves: DockCurves; dev: Device; at: CurvePoint; bounds: CurveBounds }): DockCurves | null {
  const { curves, dev, bounds } = args;
  const r = rankedOf({ curves, dev, modes: bounds.modes });
  if (!r) return null;
  const { temp_min_c: lo, temp_max_c: hi, max_points: max } = bounds.limits;
  const v = rankAt({ dev, y: args.at.y, bounds });
  const placed = placeAdded({ temps: r.temps, ranks: r.ranks, t: args.at.t, v, lo, hi, max });
  if (!placed) return null;
  const temps = [...r.temps];
  const ranks = [...r.ranks];
  temps.splice(placed.i, 0, args.at.t);
  ranks.splice(placed.i, 0, placed.v);
  return withRanked({ curves, dev, r: { temps, ranks }, modes: bounds.modes });
}

/** Curve `dev` without point `i`; its last point stays. */
export function dropPoint(args: { curves: DockCurves; dev: Device; i: number }): DockCurves {
  const { curves, i } = args;
  if (args.dev === "fan") return curves.fan ? { ...curves, fan: { ...curves.fan, points: dropAt(curves.fan.points, { i, min: 1 }) } } : curves;
  return curves.pump ? { ...curves, pump: { ...curves.pump, points: dropAt(curves.pump.points, { i, min: 1 }) } } : curves;
}

/** The warnings for the pump steps `curve` reaches, each once, in the order reached. */
export function pumpCautions(curve: PumpCurve | null, caution: Readonly<Record<string, string>> | null | undefined): string[] {
  const reached = [...new Set((curve?.points ?? []).map((p) => p.mode))];
  return reached.flatMap((m) => (caution?.[m] ? [`⚠ ${caution[m]}`] : []));
}

/**
 * Why the pump curve can't be saved, or '': the daemon's own rule. `off`
 * stops the pump, so it's for the cool end only: the curve may not end on
 * it, and must start the pump again by the limit's `pump_off_max_c`.
 */
export function pumpBlock(args: { curve: PumpCurve | null; off: string | null | undefined; limits: CurveLimits | null }): string {
  const { off } = args;
  const pts = args.curve?.points ?? [];
  if (!off || !pts.some((p) => p.mode === off)) return "";
  const name = capitalise(off);
  if (pts[pts.length - 1]?.mode === off) {
    return `⛔ The curve ends on ${name}: the pump would stay stopped however hot it gets.`;
  }
  const max = args.limits?.pump_off_max_c;
  const on = pts.find((p) => p.mode !== off);
  if (max === undefined || !on || on.temp_c <= max) return "";
  return `⛔ ${name} up to ${String(on.temp_c)} °C: a stopped pump must be running again by ${String(max)} °C, `
    + `or the loop's water stands still while the machine heats up. Move the first running step to ${String(max)} °C or below.`;
}

/** The hotter of the CPU and GPU, the temperature the dock's curves follow; null when neither is read. */
export function hotOf(tel: Telemetry): number | null {
  const temps = [readFigure(tel, "cpu_temp_c"), readFigure(tel, "gpu_temp_c")].filter((t) => t !== null);
  return temps.length ? Math.max(...temps) : null;
}

/** Where the dock is on curve `dev`'s chart: what it was last sent, at the temperature now. */
function liveOf(args: { dev: Device; status: Dock | null; tel: Telemetry; modes: readonly string[] }): CurvePoint | null {
  const sent = args.dev === "fan" ? args.status?.fan : args.status?.pump;
  const t = hotOf(args.tel);
  if (sent === null || sent === undefined || t === null) return null;
  const y = typeof sent === "number" ? sent : stepY(stepIndex(args.modes, sent), args.modes.length);
  return { t, y };
}

/**
 * Curve `dev`'s chart: the fan's duty as a line, the pump's steps held from
 * each point to the next. Read-only for the dock's own, or without the
 * daemon's limits; the ring only on the profile in force.
 */
export function curveSpec(args: {
  curves: DockCurves; dev: Device; status: Dock | null; tel: Telemetry; modes: readonly string[];
  readonly: boolean; live: boolean;
}): CurveSpec {
  const { dev, modes, status } = args;
  const live = args.live ? liveOf({ dev, status, tel: args.tel, modes }) : null;
  if (dev === "fan") {
    const pts = args.curves.fan?.points ?? [];
    return {
      points: pts.map((p) => ({ t: p.temp_c, y: p.duty, tip: `${String(p.temp_c)}°C → ${String(p.duty)}%` })),
      path: "line", readonly: args.readonly, live,
    };
  }
  const pts = args.curves.pump?.points ?? [];
  return {
    points: pts.map((p) => ({
      t: p.temp_c, y: stepY(stepIndex(modes, p.mode), modes.length), tip: `${String(p.temp_c)}°C → ${pumpName(status, p.mode)}`,
    })),
    path: "step", steps: stepNames(modes), readonly: args.readonly, live,
  };
}
