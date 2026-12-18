// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import {
  baseCpuPower, choicesEdited, coolView, CUSTOM, draftLabel, hasDraft, inForceSettings, isInForce, presetFixed,
  saveBody, selected, selKey, settingsOf, shown, toolsOf, viewLabel,
} from "./perf";
import { draft, LISTING, MINE, POWER, view } from "./testdata";

describe("the preset shown", () => {
  it("is the one picked, else the one running, else Custom", () => {
    expect(selKey(view())).toBe("beast");
    expect(selKey(view({ picked: "u1" }))).toBe("u1");
    expect(selKey(view({ listing: { ...LISTING, applied: null } }))).toBe(CUSTOM);
    expect(selected(view({ listing: { ...LISTING, applied: null } }))).toBeNull();
  });

  it("is fixed when it's the machine's own", () => {
    expect(presetFixed(view())).toBe(true);
    expect(presetFixed(view({ picked: "u1" }))).toBe(false);
  });

  it("is named with the cooling shown, when there's more than one", () => {
    expect(viewLabel(view(), MINE)).toBe("🔥 Mine · Air");
    expect(viewLabel(view({ cool: "water" }), null)).toBe("Custom · Water");
    const one = { ...LISTING, cooling: { now: "air", kinds: LISTING.cooling.kinds.slice(0, 1) } };
    expect(viewLabel(view({ listing: one }), MINE)).toBe("🔥 Mine");
  });

  it("shows the cooling picked, if the machine has it", () => {
    expect(coolView(view({ cool: "water" }))).toBe("water");
    expect(coolView(view({ cool: "ice" }))).toBe("air");
  });
});

describe("the settings shown", () => {
  it("are a preset's own for the cooling shown", () => {
    const air = shown(view({ picked: "u1" }));
    expect(air.cpuSystem).toBe(false);
    expect(air.cpuPower).toEqual({ sustained: 90, short: 120 });
    expect(air.tools.cpu).toEqual([{ name: "ryzenadj", args: "--stapm" }]);
    expect(air.fanProfile).toBe("Quiet");
    const water = shown(view({ picked: "u1", cool: "water" }));
    expect(water.cpuSystem).toBe(true);
    expect(water.dockProfile).toBe("Cold");
  });

  it("are the draft, only for the preset and cooling it was made from", () => {
    const d = draft("u1", { gpuSystem: false, gpuOffset: 20 });
    expect(hasDraft(view({ picked: "u1", draft: d }))).toBe(true);
    expect(shown(view({ picked: "u1", draft: d })).gpuOffset).toBe(20);
    expect(hasDraft(view({ picked: "u1", cool: "water", draft: d }))).toBe(false);
    expect(hasDraft(view({ draft: d }))).toBe(false);
    expect(draftLabel(view(), d)).toBe("🔥 Mine · Air");
  });

  it("are what's in force for Custom", () => {
    const v = view({
      listing: { ...LISTING, applied: null },
      profile: { native_mode: "beast", cpu_power_w: { sustained: 60, short: 80 }, gpu_tools_system: false, gpu_tools: [{ name: "LACT", args: "" }] },
      power: { ...POWER, cpu_power: { ...POWER.cpu_power, system: false } },
    });
    const s = shown(v);
    expect(s.id).toBe(CUSTOM);
    expect(s.cpuSystem).toBe(false);
    expect(s.cpuPower).toEqual({ sustained: 60, short: 80 });
    expect(s.tools.gpu).toEqual([{ name: "LACT", args: "" }]);
    expect(s.tools.cpu).toEqual([]);
  });

  it("start at the mode's own CPU limits", () => {
    expect(baseCpuPower(view(), "beast")).toEqual({ sustained: 145, short: 160 });
    expect(baseCpuPower(view(), "balanced")).toEqual({});
  });
});

describe("what's in force", () => {
  it("is the preset running, as it's saved", () => {
    expect(isInForce(view(), shown(view()))).toBe(true);
    expect(isInForce(view({ picked: "u1" }), shown(view({ picked: "u1" })))).toBe(false);
  });

  it("is never the settings for a cooling the machine isn't on", () => {
    const v = view({ cool: "water" });
    expect(isInForce(v, shown(v))).toBe(false);
  });

  it("compares a draft's values only where it overrides", () => {
    const v = view();
    expect(isInForce(v, draft("beast", { cpuPower: { sustained: 1 } }))).toBe(true);
    expect(isInForce(v, draft("beast", { cpuSystem: false, cpuPower: { sustained: 1 } }))).toBe(false);
    expect(isInForce(v, { ...inForceSettings(v), id: "x" })).toBe(true);
  });

  it("knows when a draft names other fan or dock profiles", () => {
    expect(choicesEdited(view({ picked: "u1", draft: draft("u1", { fanProfile: "Quiet", cpuSystem: false }) }))).toBe(false);
    expect(choicesEdited(view({ picked: "u1", draft: draft("u1", { fanProfile: "Loud" }) }))).toBe(true);
  });
});

describe("the settings sent", () => {
  it("name a tool only when it has a name, its arguments trimmed", () => {
    const d = draft("u1", { tools: { cpu: [{ name: "", args: "x" }, { name: "ryzenadj", args: "  -a 1 " }], gpu: [] } });
    expect(toolsOf(d, "cpu")).toEqual([{ name: "ryzenadj", args: "-a 1" }]);
    expect(toolsOf(d, "gpu")).toBeNull();
  });

  it("apply the mode and, for each group the machine has, the system's or the values", () => {
    expect(settingsOf(view(), shown(view()))).toEqual({
      native_mode: "beast", cpu_power_system: true, gpu_power_system: true, cpu_freq_system: true,
      cpu_tools_system: true, gpu_tools_system: true,
    });
    const d = draft("u1", {
      cpuSystem: false, cpuPower: { sustained: 90, short: 120 }, freqSystem: false, freq: { min: 2000, max: 4000 },
      tempSystem: false, tempOffset: 5, tools: { cpu: [], gpu: [{ name: "LACT", args: "" }] },
    });
    expect(settingsOf(view(), d)).toEqual({
      native_mode: "beast", cpu_power_system: false, cpu_power_w: { sustained: 90, short: 120 },
      gpu_power_system: true, cpu_freq_system: false, cpu_freq_mhz: { min: 2000, max: 4000 },
      cpu_tools_system: true, gpu_tools_system: false, gpu_tools: [{ name: "LACT", args: "" }],
    });
  });

  it("save the draft into the preset for the cooling shown, null for what's left to the system", () => {
    const v = view({ picked: "u1", cool: "water" });
    const d = draft("u1", { cooling: "water", gpuSystem: false, gpuOffset: 10, dockProfile: "Cold" });
    expect(saveBody({ v, p: MINE, vs: d })).toEqual({
      id: "u1", name: "Mine", base: "beast", cooling: "water", cpu_power_w: null, cpu_temp_offset_c: null,
      gpu_ctgp_offset: 10, cpu_freq_mhz: null, cpu_tools: null, gpu_tools: null, fan_profile: null, dock_profile: "Cold",
    });
  });
});
