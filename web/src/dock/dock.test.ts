// SPDX-License-Identifier: MIT
import type { Dock, DockProfiles, FanCurve, PumpCurve } from "$client";
import { describe, expect, it } from "vitest";
import type { Daemon } from "../lib/daemon.svelte";
import {
  barState, boundsOf, curveCard, curvesToAdd, defaultText, draftOf, fillState, flowTag, profileChoices, selected,
  sentText, shown, startCurves, type DockView,
} from "./dock";
import { DockPage } from "./dock.svelte";

const fan = (...pts: [number, number][]): FanCurve =>
  ({ points: pts.map(([temp_c, duty]) => ({ temp_c, duty })), hysteresis_c: 5 });
const pump = (...pts: [number, string][]): PumpCurve =>
  ({ points: pts.map(([temp_c, mode]) => ({ temp_c, mode })), hysteresis_c: 10 });

const QUIET = { name: "Quiet", builtin: false, fan: fan([30, 7], [60, 20]), pump: pump([30, "off"], [75, "low"]) };
const PROFILES: DockProfiles = {
  supported: true, in_force: "Quiet", pump_modes: ["off", "low", "medium", "high", "max"], pump_off: "off",
  profiles: [{ name: "System", builtin: true, fan: null, pump: null }, QUIET, { name: "Loud", builtin: false, fan: null, pump: null }],
};
const STATUS: Dock = {
  ok: true, running: true, present: true, fan: 7, pump: "off", pump_off: "off", fan_range: { min: 0, max: 100 },
  pump_modes: ["off", "low", "medium", "high", "max"], pump_caution: { max: "spare it" },
  limits: { temp_min_c: 30, temp_max_c: 100, max_points: 16, hysteresis_max_c: 15, pump_off_max_c: 75 },
  defaults: { fan: 60, pump: "medium", fan_curve: fan([30, 30], [90, 100]), pump_curve: pump([30, "low"], [85, "max"]) },
};

function view(over: Partial<DockView> = {}): DockView {
  return { profiles: PROFILES, status: STATUS, picked: null, draft: null, ...over };
}

describe("the profile shown", () => {
  it("is the one picked, else the one in force, else System", () => {
    expect(selected(view())).toBe("Quiet");
    expect(selected(view({ picked: "Loud" }))).toBe("Loud");
    expect(selected(view({ picked: "Gone" }))).toBe("Quiet");
    expect(selected(view({ profiles: { ...PROFILES, in_force: null } }))).toBe("System");
  });

  it("shows the draft of the one picked, and the dock's own as read-only", () => {
    const draft = { name: "Quiet", fan: null, pump: QUIET.pump };
    expect(shown(view({ draft }))).toMatchObject({ name: "Quiet", fan: null, draft: true, builtin: false });
    expect(shown(view({ draft, picked: "Loud" })).draft).toBe(false);
    expect(shown(view({ picked: "System" }))).toMatchObject({ builtin: true, fan: null, pump: null });
  });

  it("drafts a copy, so an edit leaves the saved curves alone", () => {
    const d = draftOf(shown(view()));
    d.fan?.points.push({ temp_c: 90, duty: 100 });
    expect(QUIET.fan.points).toHaveLength(2);
  });

  it("adds a profile from the draft of the one it's from, else from its saved curves", () => {
    const draft = { name: "Quiet", fan: null, pump: null };
    expect(curvesToAdd(view({ draft }), "Quiet")).toEqual({ fan: null, pump: null });
    expect(curvesToAdd(view(), "Quiet").pump).toBe(QUIET.pump);
  });

  it("marks the one in force among the choices", () => {
    expect(profileChoices(view()).map((c) => c.name)).toEqual(["System", "Quiet · in force", "Loud"]);
    expect(profileChoices(view())[0]?.builtin).toBe(true);
  });
});

describe("the action bar", () => {
  it("has nothing to undo or save until there's a draft", () => {
    expect(barState(view(), "")).toEqual(
      { name: "Quiet", detail: "in force", undo: "Nothing has changed", save: "Nothing has changed" });
  });

  it("saves a draft, unless its pump curve is refused", () => {
    const v = view({ picked: "Loud", draft: { name: "Loud", fan: null, pump: null } });
    expect(barState(v, "")).toMatchObject({ detail: "unsaved changes, not in force", undo: "", save: "" });
    expect(barState(v, "⛔").save).toBe("The pump curve stops the pump where it may not");
  });

  it("never saves into the dock's own", () => {
    const v = view({ picked: "System", draft: { name: "System", fan: null, pump: null } });
    expect(barState(v, "").save).toContain("System is the dock's own and can't change");
  });
});

describe("the cards", () => {
  it("says what was sent only for the profile in force", () => {
    expect(curveCard({ v: view(), dev: "fan", tel: {} }).sent).toBe("7 %");
    expect(curveCard({ v: view(), dev: "pump", tel: {} }).sent).toBe("Off");
    expect(curveCard({ v: view({ picked: "Loud" }), dev: "fan", tel: {} }).sent).toBeNull();
  });

  it("is read-only for the dock's own, and without the daemon's limits", () => {
    expect(curveCard({ v: view({ picked: "System" }), dev: "fan", tel: {} }).spec.readonly).toBe(true);
    const bare = view({ status: { ...STATUS, limits: null } });
    expect(curveCard({ v: bare, dev: "fan", tel: {} }).spec.readonly).toBe(true);
    expect(boundsOf(bare)).toBeNull();
    expect(boundsOf(view())?.limits.max_points).toBe(16);
  });

  it("says the pump's stop step and its limit, from the daemon", () => {
    const card = curveCard({ v: view(), dev: "pump", tel: { sensors: { cpu_temp_c: 48.6 } } });
    expect(card.offNote).toContain("Off stops the pump: only at the cool end, and the curve must start it again by 75 °C.");
    expect(card.hot).toBe("49 °C");
    expect(card.block).toBe("");
    expect(card.voltsUnknown).toBe(true);
    expect(card.hystMax).toBe(15);
  });

  it("says what each runs at with no curve, where the daemon says", () => {
    expect(defaultText(STATUS, "fan")).toBe("60 %");
    expect(defaultText(STATUS, "pump")).toBe("Medium");
    expect(defaultText(null, "fan")).toBeNull();
    expect(sentText(null, "pump")).toBe("—");
    expect(startCurves(null)).toBeNull();
    expect(startCurves(STATUS)?.fan).toEqual(STATUS.defaults?.fan_curve);
  });
});

describe("the link", () => {
  it("shows the flow meter only once it reported, and not while filling", () => {
    expect(flowTag({ ...STATUS, flow: null })).toBeNull();
    expect(flowTag({ ...STATUS, flow: true })).toEqual({ text: "coolant flowing", warn: false });
    expect(flowTag({ ...STATUS, flow: false })).toEqual({ text: "no flow (pump off)", warn: true });
    expect(flowTag({ ...STATUS, flow: false, pump: "low" })).toEqual({ text: "no coolant flow", warn: true });
    expect(flowTag({ ...STATUS, flow: true, priming: { elapsed_s: 3, total_s: 68 } })).toBeNull();
  });

  it("says how far the fill routine is, and that it's dry only with the pump running", () => {
    expect(fillState({ ...STATUS, priming: { elapsed_s: 12.4, total_s: 60 } })).toMatchObject({ total: 60, progress: "12 / 60 s" });
    expect(fillState({ ...STATUS, flow: false }).dry).toBe(false);
    expect(fillState({ ...STATUS, flow: false, pump: "low" }).dry).toBe(true);
  });
});

/** A daemon with nothing behind it: the page's edits don't call it. */
function fakeDaemon(): { daemon: Daemon; unsaved: () => boolean } {
  let hold = (): boolean => false;
  const daemon = { holdReload: (f: () => boolean) => { hold = f; return () => undefined; }, presets: null };
  return { daemon: daemon as unknown as Daemon, unsaved: () => hold() };
}

function page(): { p: DockPage; unsaved: () => boolean } {
  const { daemon, unsaved } = fakeDaemon();
  const p = new DockPage(daemon);
  p.profiles = PROFILES;
  p.status = STATUS;
  return { p, unsaved };
}

describe("the dock's draft", () => {
  it("is made at the first edit, of the profile shown, and holds the page", () => {
    const { p, unsaved } = page();
    p.move({ dev: "fan", i: 1, at: { t: 65, y: 30 } });
    expect(p.edit.draft?.name).toBe("Quiet");
    expect(p.edit.draft?.fan?.points[1]).toEqual({ temp_c: 65, duty: 30 });
    expect(QUIET.fan.points[1]).toEqual({ temp_c: 60, duty: 20 });
    expect(unsaved()).toBe(true);
  });

  it("is never made of the dock's own", () => {
    const { p } = page();
    p.show("System");
    p.add("fan", { t: 50, y: 50 });
    p.setCustom("pump", true);
    expect(p.edit.draft).toBeNull();
  });

  it("puts a device on the daemon's default curve, or back on the system's", () => {
    const { p } = page();
    p.show("Loud");
    p.setCustom("pump", true);
    expect(p.edit.draft?.pump).toEqual(STATUS.defaults?.pump_curve);
    p.setCustom("fan", false);
    expect(p.edit.draft?.fan).toBeNull();
    p.setCustom("pump", false);
    expect(p.edit.draft?.pump).toBeNull();
  });

  it("drops a draft on showing another, and says so", () => {
    const { p } = page();
    p.setHysteresis("pump", 4);
    expect(p.edit.draft?.pump?.hysteresis_c).toBe(4);
    p.show("Loud");
    expect(p.edit.draft).toBeNull();
    expect(p.edit.notice?.text).toBe("discarded the changes to Quiet");
  });

  it("adds and drops points within the daemon's limits", () => {
    const { p } = page();
    p.add("pump", { t: 90, y: 100 });
    expect(p.edit.draft?.pump?.points.map((q) => q.mode)).toEqual(["off", "low", "max"]);
    p.drop("pump", 0);
    p.drop("pump", 0);
    p.drop("pump", 0);
    expect(p.edit.draft?.pump?.points).toEqual([{ temp_c: 90, mode: "max" }]);
  });

  it("edits nothing without the daemon's limits", () => {
    const { p } = page();
    p.status = { ...STATUS, limits: null };
    p.move({ dev: "fan", i: 0, at: { t: 30, y: 90 } });
    expect(p.edit.draft).toBeNull();
  });
});
