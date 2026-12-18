// SPDX-License-Identifier: MIT
/**
 * The Performance section's model: plain functions of what the daemon said
 * and what's picked here (`PerfView`), so each can be read and tested alone.
 *
 * The page edits one preset at a time, never the machine: the one picked,
 * else the one running, else what's in force (Custom). A change is a draft
 * of it until Undo, Save (into one of the user's) or Apply (in force, saved
 * or not). Each preset has settings for each cooling (air, the dock's): the
 * cards show one cooling's, the one in force unless another is picked.
 */
import type {
  CpuFreq, DockProfiles, Fans, Power, PresetInfo, PresetListing, PresetSave, PresetVariant, Settings, State, ToolUse,
} from "$client";

/** What's in force when no preset matches it: not a preset, so it has no id of its own. */
export const CUSTOM = "custom";
/** The cooling with no dock: no dock profile applies in it. */
export const AIR = "air";
/** The dock's own profile, which leaves it to the system. */
export const DOCK_SYSTEM = "System";

/** The parts a preset may run tools for, as config/app.yaml lists them. */
export type ToolPart = "cpu" | "gpu";
export const TOOL_PARTS: readonly ToolPart[] = ["cpu", "gpu"];

/**
 * A preset's settings for one cooling, as the cards show and change them.
 * Each `…System` is whether the group is left to the system; its values are
 * kept either way, so switching the override back finds them.
 */
export interface PresetDraft {
  id: string;
  base: string | null;
  cooling: string;
  cpuSystem: boolean;
  cpuPower: Record<string, number>;
  tempSystem: boolean;
  tempOffset: number | null;
  gpuSystem: boolean;
  gpuOffset: number;
  freqSystem: boolean;
  freq: CpuFreq | null;
  tools: Record<ToolPart, ToolUse[]>;
  fanProfile: string | null;
  dockProfile: string | null;
}

/** What the page works from: the daemon's replies, and what's picked here. */
export interface PerfView {
  readonly listing: PresetListing;
  readonly power: Power | null;
  /** What the hardware holds, and the settings in force (/api/state). */
  readonly state: State | null;
  readonly profile: Settings | null;
  readonly fan: Fans | null;
  readonly dock: DockProfiles | null;
  /** The power source now, as the daemon names it. */
  readonly source: string | null;
  /** The preset picked; null: the one running. */
  readonly picked: string | null;
  /** The cooling picked; null: the one in force. */
  readonly cool: string | null;
  readonly draft: PresetDraft | null;
}

/** The cooling in force. */
export function coolingNow(v: PerfView): string {
  return v.listing.cooling.now || AIR;
}

/** A cooling's name, by id. */
export function coolName(v: PerfView, id: string): string {
  return v.listing.cooling.kinds.find((c) => c.id === id)?.name ?? id;
}

/** The cooling shown: the one picked, if the machine has it, else the one in force. */
export function coolView(v: PerfView): string {
  return v.cool && v.listing.cooling.kinds.some((c) => c.id === v.cool) ? v.cool : coolingNow(v);
}

/** Whether the cooling shown isn't the one in force. */
export function otherCooling(v: PerfView): boolean {
  return coolView(v) !== coolingNow(v);
}

/** The preset shown, by id: the one picked, else the one running, else Custom. */
export function selKey(v: PerfView): string {
  return v.picked || v.listing.applied || CUSTOM;
}

/** The preset shown, or null for Custom. */
export function selected(v: PerfView): PresetInfo | null {
  const key = selKey(v);
  return v.listing.presets.find((p) => p.id === key) ?? null;
}

/** Whether the preset shown is the machine's own, which can't change. */
export function presetFixed(v: PerfView): boolean {
  return !!selected(v)?.builtin;
}

/** The CPU limits mode `base` holds of its own, by limit id ({} if none). */
export function baseCpuPower(v: PerfView, base: string | null): Readonly<Record<string, number>> {
  return v.listing.native.find((m) => m.id === base)?.cpu_power_w ?? {};
}

/** Whether there's a draft of the preset and cooling shown. */
export function hasDraft(v: PerfView): boolean {
  const d = v.draft;
  return !!d && d.id === selKey(v) && d.cooling === coolView(v);
}

/** A preset as the cards name it (Custom for none), with the cooling shown if there's more than one. */
export function viewLabel(v: PerfView, p: PresetInfo | null): string {
  const name = p ? p.name : "Custom";
  return v.listing.cooling.kinds.length > 1 ? `${name} · ${coolName(v, coolView(v))}` : name;
}

/** A draft as "discarded the changes to …" names it: its preset, and its cooling if there's more than one. */
export function draftLabel(v: PerfView, d: PresetDraft): string {
  const name = v.listing.presets.find((p) => p.id === d.id)?.name ?? "Custom";
  return v.listing.cooling.kinds.length > 1 ? `${name} · ${coolName(v, d.cooling)}` : name;
}

function copyTools(list: readonly ToolUse[] | null | undefined): ToolUse[] {
  return (list ?? []).map((t) => ({ ...t }));
}

/** Preset `p`'s settings as saved, for cooling `c`. */
export function savedSettings(p: PresetInfo, c: string): PresetDraft {
  const s: PresetVariant | PresetInfo = p.cooling[c] ?? p;
  const none = (x: unknown): boolean => x === null || x === undefined;
  return {
    id: p.id, base: p.base, cooling: c,
    cpuSystem: none(s.cpu_power_w), cpuPower: { ...s.cpu_power_w },
    tempSystem: none(s.cpu_temp_offset_c), tempOffset: s.cpu_temp_offset_c ?? null,
    gpuSystem: none(s.gpu_ctgp_offset), gpuOffset: s.gpu_ctgp_offset ?? 0,
    freqSystem: none(s.cpu_freq_mhz), freq: s.cpu_freq_mhz ? { ...s.cpu_freq_mhz } : null,
    tools: { cpu: copyTools(s.cpu_tools), gpu: copyTools(s.gpu_tools) },
    fanProfile: s.fan_profile ?? null, dockProfile: s.dock_profile ?? null,
  };
}

/** The fan and dock profiles in force, by name (null: the system's). */
export function choicesInForce(v: PerfView): { fanProfile: string | null; dockProfile: string | null } {
  const f = v.fan;
  const dock = v.dock?.in_force || DOCK_SYSTEM;
  return {
    fanProfile: f?.supported && !f.system ? f.active_profile || null : null,
    dockProfile: coolingNow(v) === AIR || dock === DOCK_SYSTEM ? null : dock,
  };
}

/** The CPU and GPU tools the profile in force runs. */
export function toolsInForce(profile: Settings | null): Record<ToolPart, ToolUse[]> {
  const pr = profile ?? {};
  return {
    cpu: pr.cpu_tools_system === false ? copyTools(pr.cpu_tools) : [],
    gpu: pr.gpu_tools_system === false ? copyTools(pr.gpu_tools) : [],
  };
}

/** What's in force, as a preset's settings: Custom's. */
export function inForceSettings(v: PerfView): PresetDraft {
  const sys = (g: keyof Power): boolean => v.power?.[g].system !== false;
  const pr = v.profile ?? {};
  return {
    id: CUSTOM, base: v.listing.current.base ?? null, cooling: coolingNow(v),
    cpuSystem: sys("cpu_power"), cpuPower: { ...pr.cpu_power_w },
    tempSystem: sys("cpu_temp_limit"), tempOffset: pr.cpu_temp_offset_c ?? null,
    gpuSystem: sys("gpu_power"), gpuOffset: pr.gpu_ctgp_offset ?? 0,
    freqSystem: sys("cpu_freq"), freq: pr.cpu_freq_mhz ? { ...pr.cpu_freq_mhz } : null,
    tools: toolsInForce(v.profile),
    ...choicesInForce(v),
  };
}

/** What the cards show: the draft, else the preset shown's settings, else what's in force. */
export function shown(v: PerfView): PresetDraft {
  if (hasDraft(v) && v.draft) return v.draft;
  const p = selected(v);
  return p ? savedSettings(p, coolView(v)) : inForceSettings(v);
}

/** Settings `vs`'s tools for `part`, named ones only, their arguments trimmed; null for none. */
export function toolsOf(vs: PresetDraft, part: ToolPart): ToolUse[] | null {
  const out = vs.tools[part].filter((t) => t.name).map((t) => ({ name: t.name, args: t.args.trim() }));
  return out.length ? out : null;
}

function sameNumbers(a: Readonly<Record<string, number>> | null, b: Readonly<Record<string, number>> | null): boolean {
  const x = a ?? {};
  const y = b ?? {};
  const keys = Object.keys(x);
  return keys.length === Object.keys(y).length && keys.every((k) => x[k] === y[k]);
}

/** Whether `a` and `b` leave the same groups to the system, and override the rest with the same values. */
function sameGroups(a: PresetDraft, b: PresetDraft): boolean {
  const freq = (x: CpuFreq | null): Record<string, number> | null => (x ? { min: x.min, max: x.max } : null);
  // Each group: both left to the system, or both overriding with the same values.
  const same = (sys: [boolean, boolean], values: () => boolean): boolean => sys[0] === sys[1] && (sys[0] || values());
  return same([a.cpuSystem, b.cpuSystem], () => sameNumbers(a.cpuPower, b.cpuPower))
    && same([a.tempSystem, b.tempSystem], () => a.tempOffset === b.tempOffset)
    && same([a.gpuSystem, b.gpuSystem], () => a.gpuOffset === b.gpuOffset)
    && same([a.freqSystem, b.freqSystem], () => sameNumbers(freq(a.freq), freq(b.freq)));
}

/** Whether settings `vs` are the ones in force (never, in a cooling that isn't). */
export function isInForce(v: PerfView, vs: PresetDraft): boolean {
  if (otherCooling(v)) return false;
  const f = inForceSettings(v);
  return vs.base === f.base && sameGroups(vs, f)
    && TOOL_PARTS.every((k) => JSON.stringify(toolsOf(vs, k)) === JSON.stringify(toolsOf(f, k)))
    && vs.fanProfile === f.fanProfile && vs.dockProfile === f.dockProfile;
}

/** Whether the draft names other fan or dock profiles than its preset does. */
export function choicesEdited(v: PerfView): boolean {
  const p = selected(v);
  const d = v.draft;
  if (!p || !d || !hasDraft(v)) return false;
  const s = savedSettings(p, coolView(v));
  return d.fanProfile !== s.fanProfile || d.dockProfile !== s.dockProfile;
}

/**
 * Settings `vs` as /api/apply takes them: the mode, and for each group the
 * machine has, the system's or the values. The fans and the dock aren't
 * among them: they follow a saved preset only.
 */
export function settingsOf(v: PerfView, vs: PresetDraft): Settings {
  const has = (g: keyof Power): boolean => !!v.power?.[g].supported;
  const out: Settings = {};
  if (vs.base) out.native_mode = vs.base;
  if (has("cpu_power")) {
    out.cpu_power_system = vs.cpuSystem;
    if (!vs.cpuSystem) out.cpu_power_w = { ...vs.cpuPower };
  }
  if (has("cpu_temp_limit")) {
    out.cpu_temp_limit_system = vs.tempSystem;
    if (!vs.tempSystem) out.cpu_temp_offset_c = vs.tempOffset;
  }
  if (has("gpu_power")) {
    out.gpu_power_system = vs.gpuSystem;
    if (!vs.gpuSystem) out.gpu_ctgp_offset = vs.gpuOffset;
  }
  if (has("cpu_freq")) {
    out.cpu_freq_system = vs.freqSystem;
    if (!vs.freqSystem) out.cpu_freq_mhz = vs.freq;
  }
  const cpu = toolsOf(vs, "cpu");
  const gpu = toolsOf(vs, "gpu");
  out.cpu_tools_system = cpu === null;
  if (cpu) out.cpu_tools = cpu;
  out.gpu_tools_system = gpu === null;
  if (gpu) out.gpu_tools = gpu;
  return out;
}

/** What Save sends for preset `p`: draft `vs`, for the cooling shown; null for each group left to the system. */
export function saveBody(args: { v: PerfView; p: PresetInfo; vs: PresetDraft }): PresetSave {
  const { p, vs } = args;
  return {
    id: p.id, name: p.label, base: p.base, cooling: coolView(args.v),
    cpu_power_w: vs.cpuSystem ? null : { ...vs.cpuPower },
    cpu_temp_offset_c: vs.tempSystem ? null : vs.tempOffset,
    gpu_ctgp_offset: vs.gpuSystem ? null : vs.gpuOffset,
    cpu_freq_mhz: vs.freqSystem ? null : vs.freq,
    cpu_tools: toolsOf(vs, "cpu"), gpu_tools: toolsOf(vs, "gpu"),
    fan_profile: vs.fanProfile, dock_profile: vs.dockProfile,
  };
}
