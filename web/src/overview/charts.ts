// SPDX-License-Identifier: MIT
/**
 * The Overview's graphs as geometry: each function takes the readings and
 * the tile's size and returns the marks to draw. The reading style picks the
 * chart: a line (gauge), bars, a heat strip (ramp) or a polar plot (radial).
 */
import { HISTORY_LENGTH } from "../lib/consts";
import { clampUnit } from "./gauges";

/** A tile's drawing area, in its own pixels. */
export interface Frame { readonly width: number; readonly height: number; readonly peak: number }

export interface GridLine { readonly y: number; readonly label: string }
export interface Bar { readonly x: number; readonly y: number; readonly width: number; readonly height: number; readonly last: boolean }
export interface Cell { readonly x: number; readonly width: number; readonly opacity: number }
export interface Spoke { readonly x0: number; readonly y0: number; readonly x1: number; readonly y1: number; readonly opacity: number; readonly last: boolean }

const PAD = 12;
const POLAR_INNER = 11;

/** The y of `value` on a frame: 0 at the foot, `peak` at the top, inside the padding. */
function scaleY(frame: Frame, value: number): number {
  return frame.height - PAD - (value / frame.peak) * (frame.height - PAD * 2);
}

/** Where a graph's scale tops out: its fixed top, or a tenth over its highest reading. */
export function findPeak(args: { readings: readonly number[]; max?: number; floor?: number }): number {
  return args.max ?? Math.max(args.floor ?? 1, ...args.readings.map((v) => v * 1.1));
}

/** The half and full lines across the frame, labelled with their values. */
export function listGrid(frame: Frame, unit: string): GridLine[] {
  return [0.5, 1].map((f) => ({ y: scaleY(frame, frame.peak * f), label: `${String(Math.round(frame.peak * f))}${unit}` }));
}

/** The line chart's points, oldest at the left edge, newest at the right. */
export function plotLine(frame: Frame, readings: readonly number[]): string {
  const step = readings.length < 2 ? 0 : frame.width / (readings.length - 1);
  return readings.map((v, i) => `${(i * step).toFixed(1)},${scaleY(frame, v).toFixed(1)}`).join(" ");
}

/** The y of the newest reading, for the dot at the line's end. */
export function locateLast(frame: Frame, readings: readonly number[]): number {
  return scaleY(frame, readings.at(-1) ?? 0);
}

/**
 * One bar per reading in HISTORY_LENGTH fixed slots, filling from the right,
 * so a fresh page doesn't stretch five bars across the whole width.
 */
export function plotBars(frame: Frame, readings: readonly number[]): Bar[] {
  const slot = frame.width / HISTORY_LENGTH;
  const x0 = (HISTORY_LENGTH - readings.length) * slot;
  return readings.map((v, i) => {
    const height = Math.max(0, frame.height - PAD - scaleY(frame, v));
    return { x: x0 + i * slot + 0.8, y: frame.height - PAD - height, width: Math.max(1, slot - 1.6), height,
      last: i === readings.length - 1 };
  });
}

/** A heat strip: each reading's cell as bright as its share of the scale. */
export function plotCells(frame: Frame, readings: readonly number[]): Cell[] {
  const slot = frame.width / HISTORY_LENGTH;
  const x0 = (HISTORY_LENGTH - readings.length) * slot;
  return readings.map((v, i) => ({ x: x0 + i * slot, width: slot + 0.5, opacity: 0.05 + clampUnit(v / frame.peak) * 0.92 }));
}

/** The polar plot's radius for `value`, from a small hub to the frame's edge. */
export function scaleRadius(frame: Frame, value: number): number {
  const outer = frame.height / 2 - 7;
  return POLAR_INNER + clampUnit(value / frame.peak) * (outer - POLAR_INNER);
}

/** The polar plot: one spoke per reading, clockwise from the top. */
export function plotSpokes(frame: Frame, readings: readonly number[]): Spoke[] {
  const n = Math.max(readings.length, 1);
  const cx = frame.width / 2;
  const cy = frame.height / 2;
  return readings.map((v, i) => {
    const angle = (((i / n) * 360 - 90) * Math.PI) / 180;
    const r0 = scaleRadius(frame, 0);
    const r1 = scaleRadius(frame, v);
    return { x0: cx + r0 * Math.cos(angle), y0: cy + r0 * Math.sin(angle), x1: cx + r1 * Math.cos(angle),
      y1: cy + r1 * Math.sin(angle), opacity: 0.28 + clampUnit(v / frame.peak) * 0.72, last: i === readings.length - 1 };
  });
}

/** What the graphs span, from how often the daemon samples. */
export function describeSpan(sampleMs: number): string {
  const seconds = Math.round((HISTORY_LENGTH * sampleMs) / 1000);
  if (seconds === 60) return "the last minute";
  if (seconds < 120) return `the last ${String(seconds)} s`;
  return `the last ${String(Math.round(seconds / 60))} min`;
}

/** A graph's current figure: one decimal and its unit, a dash for none. */
export function formatFigure(value: number | null, unit: string): string {
  return value === null ? "—" : `${String(Math.round(value * 10) / 10)} ${unit}`;
}
