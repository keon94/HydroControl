// SPDX-License-Identifier: MIT
/**
 * What the section's tests read: a machine with two modes (Beast, refused
 * on battery, and Balanced), a preset of the user's made from Beast, and
 * the two coolings, as /api/presets and /api/power would answer.
 */
import type { CpuPowerSpec, Power, PresetInfo, PresetListing } from "$client";
import type { PerfView, PresetDraft } from "./perf";

function builtin(id: string, name: string): PresetInfo {
  return {
    id, name, label: name, icon: "", desc: `${name}, as the machine has it`, active: true, builtin: true, base: id,
    cooling: { air: { desc: `${name} on air` }, water: { desc: `${name} on water` } },
  };
}

/** The user's preset from Beast: its own CPU power and a tool on air, the system's on water. */
export const MINE: PresetInfo = {
  id: "u1", name: "🔥 Mine", label: "Mine", icon: "", desc: "", active: false, builtin: false, base: "beast",
  cooling: {
    air: {
      desc: "mine on air", cpu_power_w: { sustained: 90, short: 120 }, fan_profile: "Quiet",
      cpu_tools: [{ name: "ryzenadj", args: "--stapm" }],
    },
    water: { desc: "mine on water", dock_profile: "Cold" },
  },
};

export const LISTING: PresetListing = {
  applied: "beast",
  presets: [builtin("beast", "Beast"), MINE, builtin("balanced", "Balanced")],
  on_power: { ac: "beast", battery: "balanced" },
  cooling: {
    now: "air",
    kinds: [{ id: "air", label: "Air", icon: "", name: "Air" }, { id: "water", label: "Water", icon: "", name: "Water" }],
  },
  current: { base: "beast" },
  tools: { cpu: ["ryzenadj"], gpu: ["LACT"] },
  native: [
    { id: "beast", name: "beast", label: "Beast", icon: "", desc: "", refused_on: ["battery"], cpu_power_w: { sustained: 145, short: 160 } },
    { id: "balanced", name: "balanced", label: "Balanced", icon: "", desc: "", refused_on: [] },
  ],
  power_now: "ac",
  button: { listening: true, presses: 0 },
};

export const CPU_WATTS: CpuPowerSpec = {
  readable: false, limits: [
    { id: "sustained", label: "Sustained", min_w: 25, max_w: 145, description: "" },
    { id: "short", label: "Short", min_w: 25, max_w: 160, description: "" },
  ],
};

export const POWER: Power = {
  cpu_power: { supported: true, system: true, spec: CPU_WATTS },
  cpu_temp_limit: { supported: false, system: true },
  gpu_power: { supported: true, system: true, spec: { min_w: 0, max_w: 50, base_w: 95 } },
  cpu_freq: { supported: true, system: true, spec: { min_mhz: 1217, max_mhz: 5461 } },
};

/** The page as it opens: Beast running on air, from the mains, nothing picked. */
export function view(over: Partial<PerfView> = {}): PerfView {
  return {
    listing: LISTING, power: POWER, state: null, profile: { native_mode: "beast" }, fan: null, dock: null,
    source: "ac", picked: null, cool: null, draft: null, ...over,
  };
}

/** A draft of preset `id` on air, everything left to the system. */
export function draft(id: string, over: Partial<PresetDraft> = {}): PresetDraft {
  return {
    id, base: "beast", cooling: "air", cpuSystem: true, cpuPower: {}, tempSystem: true, tempOffset: null,
    gpuSystem: true, gpuOffset: 0, freqSystem: true, freq: null, tools: { cpu: [], gpu: [] },
    fanProfile: null, dockProfile: null, ...over,
  };
}
