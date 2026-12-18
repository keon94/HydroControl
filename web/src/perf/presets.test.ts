// SPDX-License-Identifier: MIT
import { describe, expect, it } from "vitest";
import { buttonNote, overriddenBy, perfBar, presetColumns, presetsStatus } from "./presets";
import { draft, LISTING, view } from "./testdata";

describe("the presets card", () => {
  it("has a column per mode, its default first, then the user's presets made from it", () => {
    const cols = presetColumns(view({ picked: "u1" }));
    expect(cols.map((c) => [c.mode.id, c.on])).toEqual([["beast", true], ["balanced", false]]);
    const [beast] = cols;
    expect(beast?.rows.map((r) => [r.name, r.sel, r.running, r.active])).toEqual([
      ["Default", false, true, true], ["🔥 Mine", true, false, false],
    ]);
    expect(beast?.rows[1]?.title).toBe("mine on air");
    expect(beast?.rows[1]?.dotTitle).toBe("Make it Beast's active preset, without applying it");
    expect(presetColumns(view({ cool: "water" }))[0]?.rows[0]?.title).toBe("Beast on water");
  });

  it("says what's running, and what Custom is based on", () => {
    expect(presetsStatus(view())).toBe("Beast · Air");
    expect(presetsStatus(view({ listing: { ...LISTING, applied: null } }))).toBe("Custom, based on Beast · Air");
  });

  it("says what the performance button does, or why it isn't in use", () => {
    expect(buttonNote(view())).toMatch(/steps through the modes/);
    const off = { ...LISTING, button: { listening: false, presses: 0, error: "no device" } };
    expect(buttonNote(view({ listing: off }))).toBe("The performance button beside the power key isn't in use: no device.");
  });
});

describe("Apply now", () => {
  it("says what replaces it", () => {
    expect(overriddenBy(view())).toBe("Puts these settings in force now, in place of what's running. They stay until "
      + "something set to replace them happens: plugging in the power brick puts Beast in force; unplugging puts "
      + "Balanced in force; the performance button steps to the next mode.");
    const none = { ...LISTING, on_power: {}, button: { listening: false, presses: 0 } };
    expect(overriddenBy(view({ listing: none }))).toMatch(/Nothing is set to replace them/);
  });

  it("can't put in force what already is", () => {
    expect(perfBar(view()).apply).toBe("Already in force");
    expect(perfBar(view({ picked: "u1" })).apply).toBe("");
  });

  it("can't put a mode in force on a power source the firmware refuses it on", () => {
    expect(perfBar(view({ picked: "u1", source: "battery" })).apply)
      .toBe("Beast can't be used on battery: the firmware keeps the mode it's in");
  });

  it("can't put in force the settings for a cooling the machine isn't on", () => {
    expect(perfBar(view({ cool: "water" })).apply).toBe("These are the settings for Water; the machine is on Air");
    expect(perfBar(view({ cool: "water" })).detail).toBe("not in force: the machine is on Air");
  });

  it("asks for a save first when the draft names other fan or dock profiles", () => {
    const v = view({ picked: "u1", draft: draft("u1", { fanProfile: "Loud" }) });
    expect(perfBar(v).apply).toBe("Save first: the fans and the dock follow a saved preset");
  });
});

describe("the bar", () => {
  it("has nothing to undo or save without a draft", () => {
    const b = perfBar(view());
    expect([b.name, b.detail, b.undo, b.save]).toEqual(["Beast · Air", "in force", "Nothing has changed", "Nothing has changed"]);
  });

  it("saves only into the user's own presets", () => {
    const beast = perfBar(view({ draft: draft("beast", { gpuSystem: false }) }));
    expect(beast.save).toBe("Beast is the machine's own and can't change: right-click it to add a preset of your own");
    expect(beast.detail).toBe("unsaved changes");
    const custom = view({ listing: { ...LISTING, applied: null }, draft: draft("custom", { gpuSystem: false }) });
    expect(perfBar(custom).save).toBe("Custom isn't a preset: right-click a preset to add one");
    const mine = perfBar(view({ picked: "u1", draft: draft("u1") }));
    expect([mine.undo, mine.save]).toEqual(["", ""]);
  });
});
