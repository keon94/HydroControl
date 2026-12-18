// SPDX-License-Identifier: MIT
/**
 * The System section's reckoning, apart from how it is drawn: which switches
 * a flip turns off, what the presets menu lists, how a setting found at boot
 * reads.
 */
import type { ChargeMode, Difference, Gpu, LockDefaults, NativeMode, OnPower, PresetInfo, Risk, ToggleInfo } from "$client";
import { POWER_SOURCES } from "../lib/consts";

/** The settings that flipping `toggle` writes: on turns off the ones it excludes. */
export function toggleSettings(args: { toggle: ToggleInfo; on: boolean }): Record<string, boolean> {
  const out: Record<string, boolean> = { [args.toggle.id]: args.on };
  if (args.on) for (const other of args.toggle.excludes) out[other] = false;
  return out;
}

/** A mode, and the user's presets made from it: a submenu of the presets menu. */
export interface MenuMode {
  readonly mode: PresetInfo;
  readonly kids: readonly PresetInfo[];
}

/** The modes, quietest first, each with the presets made from it. */
export function menuModes(presets: readonly PresetInfo[]): MenuMode[] {
  return presets.filter((p) => p.builtin).reverse()
    .map((mode) => ({ mode, kids: presets.filter((p) => p.base === mode.id && !p.builtin) }));
}

/** The preset power `source` puts in force, or null to keep the one running. */
export function presetOn(onPower: OnPower, source: string): string | null {
  const sources: Readonly<Record<string, string | null | undefined>> = onPower;
  return sources[source] ?? null;
}

export const KEEP_RUNNING = "Keep what's running";

/** The preset `id` as the menu's button names it: its mode, then which. */
export function pickName(args: { presets: readonly PresetInfo[]; id: string | null | undefined }): string {
  const p = args.presets.find((x) => x.id === args.id);
  if (!p) return KEEP_RUNNING;
  const base = args.presets.find((x) => x.builtin && x.id === p.base) ?? p;
  return `${base.name} › ${p.builtin ? "Default" : p.label}`;
}

/** Why the firmware won't take mode `id` on power `source`, or "" if it will. */
export function modeRefusal(args: { native: readonly NativeMode[]; id: string; source: string }): string {
  const m = args.native.find((n) => n.id === args.id);
  if (!m?.refused_on.includes(args.source)) return "";
  const where = args.source === "battery" ? "battery" : POWER_SOURCES[args.source] ?? args.source;
  return `${m.label} can't be used on ${where}: the firmware keeps the mode it's in`;
}

/** A setting's name as a person reads it: charge_profile → Charging mode, cpu_power_w → CPU power w. */
export function settingName(setting: string): string {
  if (setting === "charge_profile") return "Charging mode";
  const words = setting.replace(/_/g, " ");
  return (words.charAt(0).toUpperCase() + words.slice(1)).replace(/\b(cpu|gpu|ctgp|pl\d)\b/gi, (m) => m.toUpperCase());
}

/** A setting's value as text; a charging mode by its name. */
export function settingValue(args: { setting: string; value: Difference["found"]; chargeModes: readonly ChargeMode[] }): string {
  const v = args.value;
  if (typeof v !== "string") return JSON.stringify(v);
  if (args.setting === "charge_profile") return args.chargeModes.find((c) => c.id === v)?.label ?? v;
  return v.replace(/_/g, " ");
}

export type LockPick = "none" | "on" | "off";

/** What a lock key is set to at login: on, off, or left to the desktop. */
export function lockPick(defaults: LockDefaults, lock: "num" | "caps"): LockPick {
  const d = defaults[lock];
  return d === true ? "on" : d === false ? "off" : "none";
}

/** What a lock pick sends: null hands the key back to the desktop. */
export function lockValue(pick: LockPick): boolean | null {
  return pick === "none" ? null : pick === "on";
}

/** What could stop the desktop coming back after writing GPU mode `id`. */
export function gpuRisks(gpu: Gpu, id: string | null): readonly Risk[] {
  return gpu.modes?.find((m) => m.id === id)?.risks ?? [];
}
