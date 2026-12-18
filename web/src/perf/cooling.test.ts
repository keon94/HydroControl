// SPDX-License-Identifier: MIT
import type { DockProfiles, Fans } from "$client";
import { describe, expect, it } from "vitest";
import { coolingFixed, coolingNote, coolingParts, dockChoices, fanChoices } from "./cooling";
import { view } from "./testdata";

const FAN = {
  supported: true, system: false, fans: ["cpu"], presets: {}, note: "",
  cooling: { now: "air", kinds: [] },
  by_cooling: { air: [{ name: "quiet", builtin: true, curves: {} }, { name: "Mine", builtin: false, curves: {} }], water: [] },
} as Fans;
const DOCK: DockProfiles = {
  supported: true, in_force: "System",
  profiles: [{ name: "System", builtin: true }, { name: "Cold", builtin: false }],
};

describe("the cooling card", () => {
  it("has the fans, and the dock only on its own cooling", () => {
    expect(coolingParts(view({ fan: FAN, dock: DOCK }))).toEqual({ fans: true, dock: false });
    expect(coolingParts(view({ fan: FAN, dock: DOCK, cool: "water" }))).toEqual({ fans: true, dock: true });
    expect(coolingParts(view())).toEqual({ fans: false, dock: false });
  });

  it("lists System, then the fan profiles of the cooling shown, the machine's own capitalised", () => {
    expect(fanChoices(view({ fan: FAN }))).toEqual([
      { id: "", name: "System" }, { id: "quiet", name: "Quiet" }, { id: "Mine", name: "Mine" },
    ]);
    expect(fanChoices(view({ fan: FAN, cool: "water" }))).toEqual([{ id: "", name: "System" }]);
  });

  it("lists System, then the user's dock profiles", () => {
    expect(dockChoices(view({ dock: DOCK }))).toEqual([{ id: "", name: "System" }, { id: "Cold", name: "Cold" }]);
  });

  it("is the user's presets' to choose", () => {
    expect(coolingFixed(view())).toBe(true);
    expect(coolingNote(view())).toBe("Beast is the machine's own: it leaves the fans and the dock to the system.");
    expect(coolingFixed(view({ picked: "u1" }))).toBe(false);
    expect(coolingNote(view({ picked: "u1" }))).toMatch(/^The profiles this preset puts in force on Air\./);
  });
});
