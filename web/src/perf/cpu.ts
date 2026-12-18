// SPDX-License-Identifier: MIT
/**
 * The CPU and GPU cards' arithmetic: what each slider starts at, how a pair
 * of them keeps its order while one is dragged, how a frequency snaps, and
 * what "in force" says beside a value. And the tools a preset runs: which
 * can be added, and which failed the last time they ran.
 */
import type { CpuFreq, CpuFreqSpec, CpuPowerSpec, ToolRun, ToolUse } from "$client";
import type { PresetDraft, ToolPart } from "./perf";

/** The most tools a part may run (hydroc/performance/tools.py's MAX_TOOLS). */
export const MAX_TOOLS = 8;

/** Two sliders, the second never below the first: the one moved pushes the other. */
export interface SliderPair {
  readonly lo: string;
  readonly hi: string;
}
/** Short is never below Sustained. */
export const POWER_PAIR: SliderPair = { lo: "sustained", hi: "short" };
/** The highest frequency is never below the lowest. */
export const FREQ_PAIR: SliderPair = { lo: "min", hi: "max" };

/** A frequency in MHz, as GHz to two places. */
export function ghz(mhz: number): string {
  return `${(mhz / 1000).toFixed(2)} GHz`;
}

/** A frequency slider's value: its ends exactly, else to 100 MHz. */
export function snapFreq(r: { value: number; min: number; max: number }): number {
  if (r.value - r.min < 50) return r.min;
  if (r.max - r.value < 50) return r.max;
  return Math.round(r.value / 100) * 100;
}

/**
 * Slider `id` of `pair` moved to `v`: every value as it now reads, the other
 * of the pair pushed along if they'd cross. Only the other's slider is set
 * from this while dragging, never the one moved.
 */
export function pushPair(args: {
  values: Readonly<Record<string, number>>; pair: SliderPair; id: string; v: number;
}): Record<string, number> {
  const { pair, id, v } = args;
  const out = { ...args.values, [id]: v };
  const lo = out[pair.lo];
  const hi = out[pair.hi];
  if (lo === undefined || hi === undefined || hi >= lo) return out;
  if (id === pair.lo) out[pair.hi] = lo;
  else if (id === pair.hi) out[pair.lo] = hi;
  return out;
}

/** The frequency range a preset holds, or the whole range where it holds none. */
export function freqWant(vs: PresetDraft, spec: CpuFreqSpec): CpuFreq {
  return vs.freq ?? { min: spec.min_mhz, max: spec.max_mhz };
}

/** The range let go of: each end snapped. */
export function snapRange(values: Readonly<Record<string, number>>, spec: CpuFreqSpec): CpuFreq {
  const snap = (value: number | undefined): number => snapFreq({ value: value ?? spec.min_mhz, min: spec.min_mhz, max: spec.max_mhz });
  return { min: snap(values["min"]), max: snap(values["max"]) };
}

/**
 * The CPU power limits the sliders show: the preset's own, else (left to
 * the system) what its mode holds of its own, else the top of each range.
 */
export function powerWant(args: {
  vs: PresetDraft; spec: CpuPowerSpec; start: Readonly<Record<string, number>>;
}): Record<string, number> {
  return Object.fromEntries(args.spec.limits.map((l) => [l.id, args.vs.cpuPower[l.id] ?? args.start[l.id] ?? l.max_w]));
}

/** "in force …" beside a value, where what the hardware holds differs from it; '' where it doesn't, or isn't known. */
export function heldText(args: { held: number | null | undefined; want: number; show: (n: number) => string }): string {
  const { held } = args;
  return held === null || held === undefined || held === args.want ? "" : `in force ${args.show(held)}`;
}

/** Whether a tool can be added: not to the machine's own preset, nor with none installed, nor past MAX_TOOLS. */
export function canAddTool(args: { fixed: boolean; names: readonly string[]; count: number }): boolean {
  return !args.fixed && args.names.length > 0 && args.count < MAX_TOOLS;
}

/** The names a tool's choice lists: those installed, and its own if it isn't. */
export function toolOptions(names: readonly string[], t: ToolUse): { name: string; label: string }[] {
  return [...new Set([...names, ...(t.name ? [t.name] : [])])]
    .map((n) => ({ name: n, label: names.includes(n) ? n : `${n} (not installed)` }));
}

/** What tool `t` said the last time it failed, with these arguments; null if it didn't. */
export function toolError(args: { runs: Readonly<Record<string, readonly ToolRun[]>>; part: ToolPart; t: ToolUse }): string | null {
  const a = args.t.args.trim();
  const r = args.runs[`${args.part}_tools`]?.find((x) => !x.ok && x.name === args.t.name && x.args.trim() === a);
  return r ? r.said : null;
}

/** Under a group's override: who sets it. `fixed`: the machine's own preset, which can't change. */
export function overrideNote(args: { on: boolean; fixed: boolean }): string {
  if (args.fixed) {
    return (args.on ? "Set by the machine's own preset, on top of the mode." : "Left to the system by the machine's own preset.")
      + " Right-click it to add a preset of your own to change it.";
  }
  return args.on ? "Set here, on top of the mode. Switch off to hand it back to the system."
    : "Left to the system, or to other software. Nothing is written here.";
}
