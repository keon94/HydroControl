// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import type { NativeMode, PresetInfo, ToggleInfo } from "$client";
import { lockPick, lockValue, menuModes, modeRefusal, pickName, presetOn, settingName, settingValue, toggleSettings } from "./system";

function preset(over: Partial<PresetInfo> & Pick<PresetInfo, "id">): PresetInfo {
  return { name: over.id, label: over.id, icon: "", desc: "", active: false, builtin: false,
    base: over.id, cooling: {}, ...over };
}

const PRESETS: PresetInfo[] = [
  preset({ id: "beast", name: "Beast", builtin: true }),
  preset({ id: "balanced", name: "Balanced", builtin: true }),
  preset({ id: "office", name: "Office", builtin: true }),
  preset({ id: "quiet", label: "Quiet", base: "office" }),
];

describe("toggleSettings", () => {
  const ac: ToggleInfo = { id: "ac_auto_boot", label: "Boot on AC", description: "", excludes: ["usb_powershare_high"] };

  it("turning on turns off what it excludes, in the same write", () => {
    expect(toggleSettings({ toggle: ac, on: true })).toEqual({ ac_auto_boot: true, usb_powershare_high: false });
  });

  it("turning off touches nothing else", () => {
    expect(toggleSettings({ toggle: ac, on: false })).toEqual({ ac_auto_boot: false });
  });
});

describe("the presets menu", () => {
  it("lists the modes quietest first, each with the presets made from it", () => {
    const modes = menuModes(PRESETS);
    expect(modes.map((m) => m.mode.id)).toEqual(["office", "balanced", "beast"]);
    expect(modes[0]?.kids.map((k) => k.id)).toEqual(["quiet"]);
  });

  it("names a pick by its mode, then which", () => {
    expect(pickName({ presets: PRESETS, id: "quiet" })).toBe("Office › Quiet");
    expect(pickName({ presets: PRESETS, id: "beast" })).toBe("Beast › Default");
    expect(pickName({ presets: PRESETS, id: null })).toBe("Keep what's running");
  });

  it("reads the pick per source, none as null", () => {
    expect(presetOn({ ac: "beast", battery: null }, "ac")).toBe("beast");
    expect(presetOn({ ac: "beast", battery: null }, "battery")).toBeNull();
    expect(presetOn({}, "usbc")).toBeNull();
  });

  it("says why the firmware refuses a mode on a source", () => {
    const native: NativeMode[] = [{ id: "beast", name: "beast", label: "Beast", icon: "", desc: "", refused_on: ["battery"] }];
    expect(modeRefusal({ native, id: "beast", source: "battery" })).toContain("can't be used on battery");
    expect(modeRefusal({ native, id: "beast", source: "ac" })).toBe("");
    expect(modeRefusal({ native, id: "office", source: "battery" })).toBe("");
  });
});

describe("what boot found", () => {
  it("names settings as a person reads them", () => {
    expect(settingName("charge_profile")).toBe("Charging mode");
    expect(settingName("cpu_power_w")).toBe("CPU power w");
    expect(settingName("gpu_ctgp_offset")).toBe("GPU CTGP offset");
  });

  it("shows a charging mode by its name, other values as text", () => {
    const chargeModes = [{ id: "long_haul", label: "Long haul", description: "" }];
    expect(settingValue({ setting: "charge_profile", value: "long_haul", chargeModes })).toBe("Long haul");
    expect(settingValue({ setting: "native_mode", value: "low_power", chargeModes })).toBe("low power");
    expect(settingValue({ setting: "charge_threshold", value: 80, chargeModes })).toBe("80");
  });
});

describe("lock keys", () => {
  it("reads and sends the three picks", () => {
    expect(lockPick({ num: true, caps: null }, "num")).toBe("on");
    expect(lockPick({ num: false }, "num")).toBe("off");
    expect(lockPick({}, "caps")).toBe("none");
    expect([lockValue("on"), lockValue("off"), lockValue("none")]).toEqual([true, false, null]);
  });
});
