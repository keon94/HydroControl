// SPDX-License-Identifier: MIT
/**
 * The geometry and colours of the four reading styles (the GUI polish
 * design): pure functions of a value, so the components only place marks.
 */
import { TEMP_HOT_C, TEMP_WARN_C } from "../lib/consts";
import type { Reading } from "../lib/models";

export const DIAL_R = 50;
export const RADIAL_N = 24;
export const RADIAL_R = 46;
export const RAMP_N = 20;

const RADIAL_GAP_DEG = 2.4;

export interface Point { readonly x: number; readonly y: number }
export interface Tick { readonly from: Point; readonly to: Point; readonly major: boolean }

/** Clamps `x` into 0..1. */
export function clampUnit(x: number): number {
  return Math.max(0, Math.min(1, x));
}

/** A temperature's colour: the meter's, then amber, then red. */
export function colorTemp(celsius: number): string {
  if (celsius > TEMP_HOT_C) return "var(--danger)";
  if (celsius > TEMP_WARN_C) return "var(--warn)";
  return "var(--meter)";
}

/** The colour of reading `r` at `value`; faint when there is none. */
export function colorReading(r: Reading, value: number | null): string {
  if (value === null) return "var(--faint)";
  return r.temp ? colorTemp(value) : "var(--meter)";
}

/** The colour of the segment at `fraction` of the scale (ramp and radial styles). */
export function colorSegment(r: Reading, fraction: number): string {
  return r.temp ? colorTemp(fraction * 100) : "var(--meter)";
}

/** The figure reads as text until a threshold gives it a colour of its own. */
export function colorInk(color: string): string {
  return color === "var(--meter)" ? "var(--fg)" : color;
}

/** The dial's 270° arc, open at the bottom. */
export function pathDial(radius: number): string {
  const a = radius * Math.SQRT1_2;
  return `M ${String(-a)} ${String(a)} A ${String(radius)} ${String(radius)} 0 1 1 ${String(a)} ${String(a)}`;
}

/** The point at `fraction` along the dial, at `radius` from its centre. */
export function locateDial(radius: number, fraction: number): Point {
  const angle = ((135 + fraction * 270) * Math.PI) / 180;
  return { x: radius * Math.cos(angle), y: radius * Math.sin(angle) };
}

/** The dial's ticks: every 5 %, longer every 10 %. */
export function listDialTicks(): Tick[] {
  const ticks: Tick[] = [];
  for (let v = 0; v <= 100; v += 5) {
    const major = v % 10 === 0;
    ticks.push({ from: locateDial(DIAL_R - 1, v / 100), to: locateDial(major ? DIAL_R - 9 : DIAL_R - 5.5, v / 100), major });
  }
  return ticks;
}

/** The radial style's segments: arcs around the circle, starting at the top. */
export function listRadialArcs(): string[] {
  const span = 360 / RADIAL_N;
  return Array.from({ length: RADIAL_N }, (_, i) => {
    const a0 = ((i * span + RADIAL_GAP_DEG / 2 - 90) * Math.PI) / 180;
    const a1 = (((i + 1) * span - RADIAL_GAP_DEG / 2 - 90) * Math.PI) / 180;
    const p = (a: number): string => `${(RADIAL_R * Math.cos(a)).toFixed(1)} ${(RADIAL_R * Math.sin(a)).toFixed(1)}`;
    return `M ${p(a0)} A ${String(RADIAL_R)} ${String(RADIAL_R)} 0 0 1 ${p(a1)}`;
  });
}

/** A reading as shown: whole numbers, a dash for none. */
export function formatReading(value: number | null): string {
  return value === null ? "—" : String(Math.round(value));
}
